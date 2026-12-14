import type { Entry, Master } from './types';
import { METRIC_BY_KEY } from './metrics';

export type StatusClass = 'official' | 'state' | 'gap';

export function statusOf(e: Entry | undefined | null): StatusClass {
  if (!e || e.status === 'GAP' || e.value === null || e.value === undefined) return 'gap';
  if (e.status === 'STATE_OR_REGION_ONLY') return 'state';
  return 'official';
}

export const STATUS_WORDS: Record<StatusClass, string> = {
  official: 'Official data',
  state: 'Bihar-level only',
  gap: 'Not available',
};

export function dEntry(master: Master, district: string, key: string): Entry | undefined {
  const e = master.districts[district]?.[key];
  return e && typeof e === 'object' ? (e as Entry) : undefined;
}

export function numeric(e: Entry | undefined): number | null {
  if (!e || e.status !== 'VERIFIED') return null;
  if (typeof e.value === 'boolean') return e.value ? 1 : 0;
  return typeof e.value === 'number' ? e.value : null;
}

export function districtNames(master: Master): string[] {
  return Object.keys(master.districts).sort();
}

export function divisionOfDistrict(master: Master, district: string): string {
  return master.districts[district]?.division;
}

export function columnValues(master: Master, key: string): { district: string; value: number }[] {
  const out: { district: string; value: number }[] = [];
  for (const d of Object.keys(master.districts)) {
    const v = numeric(dEntry(master, d, key));
    if (v !== null) out.push({ district: d, value: v });
  }
  return out;
}

/** Rank 1 = highest value. */
export function rankOf(master: Master, key: string, district: string): { rank: number; of: number } | null {
  const col = columnValues(master, key).sort((a, b) => b.value - a.value);
  const i = col.findIndex((x) => x.district === district);
  return i < 0 ? null : { rank: i + 1, of: col.length };
}

/** Equal-count class edges (quantiles). Returns k-1 inner breaks. */
export function quantileBreaks(values: number[], k = 5): number[] {
  const v = [...values].sort((a, b) => a - b);
  const out: number[] = [];
  for (let i = 1; i < k; i++) {
    const pos = (i * v.length) / k;
    const lo = v[Math.min(v.length - 1, Math.max(0, Math.ceil(pos) - 1))];
    out.push(lo);
  }
  // remove duplicates so classes stay distinct
  return out.filter((x, i, a) => i === 0 || x > a[i - 1]);
}

export function classOf(value: number, breaks: number[]): number {
  let c = 0;
  for (const b of breaks) if (value > b) c++;
  return c;
}

export function metricEntrySample(master: Master, key: string): Entry | undefined {
  for (const d of Object.keys(master.districts)) {
    const e = dEntry(master, d, key);
    if (e && e.status === 'VERIFIED') return e;
  }
  return dEntry(master, Object.keys(master.districts)[0], key);
}

/** Metrics usable for the map: registered, shown on the map, verified for at least 30 districts. */
export function mapMetrics(master: Master) {
  return Object.values(METRIC_BY_KEY).filter((m) => m.map && columnValues(master, m.key).length >= 30);
}

export function sumOver(master: Master, districts: string[], key: string): number | null {
  let s = 0;
  for (const d of districts) {
    const v = numeric(dEntry(master, d, key));
    if (v === null) return null;
    s += v;
  }
  return s;
}

export function stateEntry(master: Master, group: string, key: string): Entry | undefined {
  return master.state?.[group]?.[key] as Entry | undefined;
}

/** All district keys present in master, with metric definitions where known. */
export function allDistrictKeys(master: Master): string[] {
  const first = master.districts[Object.keys(master.districts)[0]];
  return Object.keys(first).filter((k) => typeof first[k] === 'object' && first[k] !== null);
}
