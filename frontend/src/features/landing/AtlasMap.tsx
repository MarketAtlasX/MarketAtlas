import { geoGraticule10, geoOrthographic, geoPath } from 'd3-geo'
import { feature } from 'topojson-client'
import type { GeometryCollection, Topology } from 'topojson-specification'
import world from 'world-atlas/countries-110m.json'

const topology = world as unknown as Topology<{ countries: GeometryCollection }>
const projection = geoOrthographic().rotate([-96, -27]).translate([320, 290]).scale(238).precision(0.4)
const path = geoPath(projection)
const land = path(feature(topology, topology.objects.countries)) ?? ''
const grid = path(geoGraticule10()) ?? ''
const hubs: Array<[number, number]> = [[121, 24], [139.7, 35.7], [103.8, 1.3], [72.9, 19.1], [55.3, 25.2], [126.9, 37.5], [31.2, 30], [116.4, 39.9], [151.2, -33.9]]
const points = hubs.map(coords => projection(coords)!)
const routes = [[0,1], [0,2], [0,3], [0,4], [1,5], [1,7], [2,8], [2,3], [2,4], [4,6], [3,6], [1,8]]
const rings = [249, 273]

export default function AtlasMap() {
  return (
    <svg viewBox="0 0 640 580" role="img" aria-label="Illustrative map of trade connections across Asia" className="w-full">
      <defs>
        <radialGradient id="ocean" cx="64%" cy="28%" r="78%">
          <stop stopColor="#164347" /><stop offset=".67" stopColor="#0b222a" /><stop offset="1" stopColor="#040e17" />
        </radialGradient>
        <radialGradient id="continents" cx="73%" cy="20%" r="82%">
          <stop stopColor="#418e85" /><stop offset=".58" stopColor="#1b5053" /><stop offset="1" stopColor="#0b222c" />
        </radialGradient>
        <radialGradient id="rim">
          <stop offset=".89" stopColor="#73fff1" stopOpacity="0" /><stop offset=".99" stopColor="#73fff1" stopOpacity=".11" /><stop offset="1" stopColor="#73fff1" stopOpacity=".42" />
        </radialGradient>
        <pattern id="dots" width="4" height="4" patternUnits="userSpaceOnUse">
          <circle r=".72" cx="2" cy="2" fill="#a1fae1" opacity=".48" />
        </pattern>
        <filter id="beacon" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="5" /></filter>
      </defs>
      {rings.map(r => <circle key={r} cx="320" cy="290" r={r} stroke="#78d9ca" strokeOpacity=".2" fill="none" strokeDasharray={r === 249 ? '1 4' : undefined} />)}
      <circle cx="320" cy="290" r="238" fill="url(#ocean)" stroke="#60cabf" />
      <path d={land} stroke="#68b9ac" strokeOpacity=".64" strokeWidth=".65" fill="url(#continents)" />
      <path d={land} fill="url(#dots)" />
      <path d={grid} fill="none" stroke="#8bf0de" strokeWidth=".6" opacity=".21" />
      <circle cx="320" cy="290" r="238" fill="url(#rim)" />
      {routes.map(([a,b]) => {
        const [x,y] = points[a], [u,v] = points[b]
        return <path key={a+'-'+b} d={`M${x} ${y} Q${(x+u)/2} ${Math.min(y,v)-Math.hypot(x-u,y-v)*.27} ${u} ${v}`}
          fill="none" stroke={a === 0 ? '#b0ffed' : '#71d6c7'} opacity={a === 0 ? .93 : .55} strokeWidth="1.3" />
      })}
      {points.map(([x,y], i) => <g key={i} transform={`translate(${x} ${y})`} fill={i ? '#89ffe2' : '#ffcf79'}>
        <circle r={i ? 7 : 12} filter="url(#beacon)" /><circle r={i ? 3 : 5} stroke="#fff" />
        <circle r={i ? 7 : 13} fill="none" stroke={i ? '#89ffe2' : '#ffcf79'} opacity=".75" />
      </g>)}
      <g fontFamily="var(--font-mono)" fontSize="12" letterSpacing="1">
        {[[0,510,355,'TAIWAN'],[2,423,466,'SINGAPORE'],[4,26,219,'DUBAI']].map(([i,x,y,label]) => {
          const [a,b] = points[Number(i)]
          return <g key={i}>
            <path d={`M${a} ${b} L${Number(x)+(a>Number(x)?98:0)} ${y}`} stroke={i ? '#8cddcd' : '#ffcf79'} opacity=".8" />
            <rect x={x} y={Number(y)-15} width="100" height="30" rx="4" fill="#07161c" stroke="#35625f" />
            <text x={Number(x)+50} y={Number(y)+4} textAnchor="middle" fill={i ? '#d7faef' : '#ffcf79'}>{label}</text>
          </g>
        })}
      </g>
    </svg>
  )
}
