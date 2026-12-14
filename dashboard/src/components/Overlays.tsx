import type { MapGeo } from '../data/mapgeo';

export interface Layers { airports?: boolean; rivers?: boolean; terminals?: boolean; rail?: boolean; ebus?: boolean; hqs?: boolean; labels?: boolean }

export type AirportKind = 'existing' | 'building' | 'proposed';
export function airportKind(status: string): AirportKind {
  const s = (status || '').toLowerCase();
  if (s.startsWith('operational')) return 'existing';
  if (s.includes('construction')) return 'building';
  return 'proposed';
}
export const shortAirport = (name: string) => name.replace(/\s*\(.*$/, '').replace(/ civil enclave.*/i, '').replace(/ \(greenfield.*/, '');

export function Overlays({ geo, layers, data }: { geo: MapGeo; layers: Layers; data: any }) {
  const L = data?.dashboard_layers;
  if (!L) return null;
  const pt = (c: number[]) => geo.proj(c as [number, number]) as [number, number];
  const line = (coords: number[][]) => coords.map((c, i) => { const p = pt(c); return (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1); }).join('');
  return (
    <g className="overlays" pointerEvents="none">
      {layers.ebus && L.ebus_trunk.features.map((f: any, i: number) => (
        <path key={'e' + i} d={line(f.geometry.coordinates)} className="ov-ebus" />
      ))}
      {layers.rail && L.rail_loops.features.map((f: any) => (
        <path key={f.properties.id} d={line(f.geometry.coordinates)} className="ov-rail" />
      ))}
      {layers.rivers && L.waterways.features.map((f: any) => {
        const pts = f.geometry.coordinates;
        const last = pt(pts[Math.floor(pts.length / 2)]);
        return (
          <g key={f.properties.id}>
            <path d={line(pts)} className="ov-river" />
            {layers.labels !== false && <text x={last[0] + 6} y={last[1] - 6} className="ov-text ov-text-river">{f.properties.id}</text>}
          </g>
        );
      })}
      {layers.hqs && L.district_hqs.features.map((f: any) => {
        const p = pt(f.geometry.coordinates);
        return <circle key={f.properties.district} cx={p[0]} cy={p[1]} r={2} className="ov-hq" />;
      })}
      {layers.terminals && L.nw1_terminals.features.map((f: any, i: number) => {
        const p = pt(f.geometry.coordinates);
        const prop = f.properties.layer === 'nw1_terminal_proposed';
        return <rect key={'t' + i} x={p[0] - 3.5} y={p[1] - 3.5} width={7} height={7} className={prop ? 'ov-term ov-prop' : 'ov-term'} />;
      })}
      {layers.airports && L.airports.features.map((f: any) => {
        const p = pt(f.geometry.coordinates);
        const k = airportKind(f.properties.status);
        const nm = shortAirport(f.properties.airport);
        return (
          <g key={f.properties.airport}>
            <circle cx={p[0]} cy={p[1]} r={k === 'proposed' ? 5 : 6} className={'ov-air ov-air-' + k} />
            {layers.labels !== false && k !== 'proposed' && <text x={p[0] + 9} y={p[1] + 4} className="ov-text">{nm}</text>}
          </g>
        );
      })}
    </g>
  );
}
