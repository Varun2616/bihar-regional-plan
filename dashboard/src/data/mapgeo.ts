import { geoMercator, geoPath, type GeoProjection } from 'd3-geo';
import { topology } from 'topojson-server';
import { mesh } from 'topojson-client';
import type { Geo } from './types';

export interface MapGeo {
  w: number; h: number; proj: GeoProjection;
  districts: { name: string; division: string; d: string; cx: number; cy: number }[];
  divisionBorders: string; outline: string;
  divisionLabels: { name: string; x: number; y: number }[];
  divisionPaths: Record<string, string>;
}

const W = 800;
const cache = new WeakMap<object, MapGeo>();

export function buildMapGeo(geo: Geo): MapGeo {
  const hit = cache.get(geo);
  if (hit) return hit;
  const proj = geoMercator().fitWidth(W, geo as any);
  const path = geoPath(proj);
  const b = path.bounds(geo as any);
  const h = Math.ceil(b[1][1] + 6);
  const topo: any = topology({ d: geo as any }, 1e5);
  const obj = topo.objects.d;
  const divisionBorders = path(mesh(topo, obj, (a: any, c: any) => a !== c && a.properties.division !== c.properties.division) as any) || '';
  const outline = path(mesh(topo, obj, (a: any, c: any) => a === c) as any) || '';
  const districts = geo.features.map((f: any) => {
    const c = path.centroid(f);
    return { name: f.properties.district, division: f.properties.division, d: path(f) || '', cx: c[0], cy: c[1] };
  });
  const divs = Array.from(new Set(geo.features.map((f: any) => f.properties.division as string)));
  const divisionLabels = divs.map((name) => {
    const fc = { type: 'FeatureCollection', features: geo.features.filter((f: any) => f.properties.division === name) };
    const c = path.centroid(fc as any);
    return { name, x: c[0], y: c[1] };
  });
  const divisionPaths: Record<string, string> = {};
  for (const name of divs) {
    divisionPaths[name] = districts.filter((d) => d.division === name).map((d) => d.d).join('');
  }
  const out = { w: W, h, proj, districts, divisionBorders, outline, divisionLabels, divisionPaths };
  cache.set(geo, out);
  return out;
}
