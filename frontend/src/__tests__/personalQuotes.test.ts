import { afterEach, expect, it, vi } from 'vitest'
import { connect, connected, disconnect, personalQuote } from '../api/personalQuotes'

afterEach(() => {
  disconnect()
  vi.unstubAllGlobals()
})

it('keeps personal access in memory and distinguishes fresh and stale quotes', async () => {
  const fetchMock = vi.fn(async () => Response.json({ c: 100, t: Math.floor(Date.now()/1000), dp: 1 }))
  vi.stubGlobal('fetch', fetchMock)
  await connect('test')
  expect(connected()).toBe(true)
  expect(await personalQuote('AAPL')).toMatchObject({ price: 100, freshness: 'live', change_percent: 1 })
  expect(fetchMock).toHaveBeenCalledWith(expect.any(URL), expect.objectContaining({ credentials: 'omit', cache: 'no-store' }))
  fetchMock.mockResolvedValueOnce(Response.json({ c: 88, t: 100 }))
  expect((await personalQuote('AAPL')).freshness).toBe('stale')
  disconnect()
  await expect(personalQuote('AAPL')).rejects.toThrow()
})

it('does not connect on quota exhaustion or missing data', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(new Response(null, { status: 429 }))
    .mockResolvedValueOnce(Response.json({ c: 0, t: 0 })))
  await expect(connect('test')).rejects.toThrow('limit')
  await expect(connect('test')).rejects.toThrow('No quote')
  expect(connected()).toBe(false)
})
