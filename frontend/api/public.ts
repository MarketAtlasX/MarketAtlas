import { XMLParser } from 'fast-xml-parser'
import { createHash } from 'node:crypto'
import { countries } from '../src/data/countries.js'

const feeds = [
  ['Federal Reserve', 'https://www.federalreserve.gov/feeds/press_all.xml'],
  ['UN News', 'https://news.un.org/feed/subscribe/en/news/all/rss.xml'],
]
async function headlines([source, endpoint]: string[]) {
  const response = await fetch(endpoint, {signal: AbortSignal.timeout(6500), redirect: 'error'})
  if (!response.ok) throw new Error('Feed unavailable')
  const xml = await response.text()
  if (xml.length > 1000000 || /<!DOCTYPE/i.test(xml)) throw new Error('Invalid feed')
  const rows = new XMLParser({processEntities: false}).parse(xml)?.rss?.channel?.item
  return (Array.isArray(rows) ? rows : [rows]).slice(0, 15).flatMap(item => {
    if (!item || typeof item.title !== 'string' || typeof item.link !== 'string') return []
    const {link: url, pubDate} = item
    if (!url.startsWith(new URL(endpoint).origin + '/') || !Number.isFinite(Date.parse(pubDate))) return []
    const title = item.title.replace(/&amp;/g, '&').replace(/&#039;/g, "'").trim()
    const fed = source === 'Federal Reserve'
    const matches = countries.filter(c => fed ? c.code === 'US' : new RegExp('\\b' + c.name + '\\b', 'i').test(title))
    const location = matches.length === 1 ? matches[0] : null
    const id = createHash('sha256').update(url).digest('hex').slice(0, 24)
    return [{
      id, title, source, event_type: fed ? 'economic' : 'geopolitical', status: 'reported',
      event_date: new Date(pubDate).toISOString(), source_urls: [{url}],
      country_code: location?.code, country: location?.name, lat: location?.lat, lng: location?.lng,
      metadata: {raw_event_id: id}, severity: 5,
    }]
  })
}

let saved: Awaited<ReturnType<typeof headlines>> = []
let updated = 0
async function reports() {
  if (Date.now() - updated > 300000) {
    const results = await Promise.allSettled(feeds.map(headlines))
    const items = results.flatMap((r, i) => r.status === 'fulfilled' ? r.value : saved.filter(x => x.source === feeds[i][0]))
    if (items.length) {
      saved = items.sort((a,b) => b.event_date.localeCompare(a.event_date))
      updated = Date.now()
    }
  }
  return saved
}

export default async function handler(req: any, res: any) {
  const path = String(req.query.resource || '').replace(/^v1\//, '')
  res.setHeader('X-Content-Type-Options', 'nosniff')
  if (req.method !== 'GET') return res.status(405).json({detail:'Read-only public workspace'})
  if (path === 'health') return res.json({status:'healthy', mode:'public'})
  if (path === 'assistant/capabilities') return res.json({structured_agent:false})
  if (path === 'market-prices') return res.json({items:[]})
  if (path.startsWith('market-data/') || path.startsWith('predict/')) return res.json({status:'unavailable', data_status:'unavailable', history:[], nodes:[], edges:[], price:null})
  if (path !== 'live-events' && path !== 'live-events/observation') return res.status(404).json({detail:'Not available in public mode'})
  const items = await reports()
  if (path === 'live-events') {
    if (items.length) res.setHeader('Cache-Control','public, s-maxage=300, stale-while-revalidate=900')
    return res.json({items, total:items.length})
  }
  const query = String(req.query.query || req.query.countryCode || req.query.ticker || '').toLowerCase().trim()
  const event = items.find(e => req.query.eventId ? e.id === req.query.eventId :
    query && ([e.country_code, e.country].some(c => c?.toLowerCase() === query) || e.title.toLowerCase().includes(query)))
  if (!event) return res.json({status:'unavailable',query,limitations:['No matching publisher report in the current feed.']})
  const status = Date.now() - Date.parse(event.event_date) > 1800000 ? 'stale' : 'live'
  return res.json({
    status, query, freshness: status === 'live' ? 'current' : 'stale',
    event: {...event, severity:null}, countries:event.country ? [event.country] : [],
    sources:[{url:event.source_urls[0].url, title:event.title, provider:event.source, published_at:event.event_date,reference:event.id}],
    provenance:{provider:event.source, observed_at:new Date(updated).toISOString(),references:[event.id]},
    provider_status:{events:status,sources:status,market_data:'unavailable',causal_graph:'unavailable'},
    uncertainty:['Country highlights reflect publisher jurisdiction or headline mentions. No price impact is established.'],
    entities:[], impacts:[], assets:[], causal_chain:[], market_observations:[]
  })
}
