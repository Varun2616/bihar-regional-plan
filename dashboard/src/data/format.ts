import type { Entry } from './types';
import { metricLabel } from './metrics';

const IN = 'en-IN';
export const fmtNum = (n: number, maxFrac = 2) =>
  n.toLocaleString(IN, { maximumFractionDigits: maxFrac });

export function humanize(key: string): string {
  const s = key.replace(/[_]+/g, ' ').replace(/\s+/g, ' ').trim();
  return s.charAt(0).toUpperCase() + s.slice(1);
}

interface UnitFmt { prefix?: string; suffix?: string; div?: number; frac?: number }

function unitFmt(unit: string | undefined): UnitFmt {
  const u = (unit || '').toLowerCase();
  if (u === 'percent') return { suffix: '%' };
  if (u === 'inr') return { prefix: '₹', frac: 0 };
  if (u === 'inr_lakh') return { prefix: '₹', suffix: ' crore', div: 100, frac: 0 };
  if (u === 'inr_crore') return { prefix: '₹', suffix: ' crore', frac: 0 };
  if (u === 'persons') return { suffix: ' people', frac: 0 };
  if (u === 'females_per_1000_males') return { suffix: ' women per 1,000 men', frac: 0 };
  if (u === 'persons_per_sqkm') return { suffix: ' people per sq km', frac: 0 };
  if (u === 'sq_km') return { suffix: ' sq km' };
  if (u === 'tonnes' || u === 'metric_tonnes') return { suffix: ' tonnes', frac: 1 };
  if (u === 'hectares') return { suffix: ' hectares', frac: 0 };
  if (u === 'index_0_1') return { suffix: ' (0 to 1 index)', frac: 3 };
  if (u.startsWith('passengers')) return { suffix: ' passengers', frac: 0 };
  if (u === 'count') return { frac: 0 };
  if (u === 'ratio') return {};
  if (u === 'metres') return { suffix: ' m' };
  if (u === 'km') return { suffix: ' km' };
  if (u === 'persons_total') return { suffix: ' people', frac: 0 };
  return { suffix: unit ? ' ' + unit.replace(/_/g, ' ') : '' };
}

export function formatValue(value: any, unit?: string, unitText?: string): string {
  if (value === null || value === undefined) return 'Not available';
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (typeof value !== 'number') return String(value);
  const f = unitFmt(unit);
  const v = f.div ? value / f.div : value;
  const body = fmtNum(v, f.frac ?? 2);
  if (unitText !== undefined) return (f.prefix || '') + body + unitText;
  return (f.prefix || '') + body + (f.suffix || '');
}

export function formatEntry(e: Entry | undefined | null, unitText?: string): string {
  if (!e) return 'Not available';
  if (e.value === null || e.value === undefined) return 'Not available';
  return formatValue(e.value, e.unit, unitText);
}

/** A number for the legend / table where space is tight. */
export function formatCompact(value: number, unit?: string): string {
  const f = unitFmt(unit);
  const v = f.div ? value / f.div : value;
  const frac = unit === 'percent' ? 1 : f.frac ?? 1;
  return (f.prefix || '') + fmtNum(v, frac) + (unit === 'percent' ? '%' : '');
}

export function yearText(e: Entry | undefined | null): string {
  if (!e || !e.year) return 'year not stated';
  const y = String(e.year);
  if (/^as published/i.test(y)) return 'year not stated by the source';
  return y;
}

const ORG_SHORT: [RegExp, string][] = [
  [/Directorate of Economics/i, 'Bihar DES'],
  [/IIPS/i, 'IIPS (NFHS)'],
  [/Office of the Registrar General/i, 'Census of India'],
  [/Ministry of Ports/i, 'Ministry of Ports, Shipping and Waterways'],
  [/Disaster Management Department/i, 'Bihar Disaster Management Dept'],
  [/PRS Legislative/i, 'PRS Legislative Research'],
  [/Press Information Bureau/i, 'PIB'],
  [/MoSPI/i, 'MoSPI'],
  [/Airports Authority/i, 'Airports Authority of India'],
  [/Ministry of Education/i, 'Ministry of Education'],
];
export function shortOrg(org?: string): string {
  if (!org) return 'Source';
  for (const [re, s] of ORG_SHORT) if (re.test(org)) return s;
  return org;
}

export function orgFromUrl(url?: string): string {
  if (!url) return 'Source';
  let h = '';
  try { h = new URL(url).hostname; } catch { return 'Source'; }
  if (h.includes('statedata.bihar') || h.includes('bihar.gov.in')) return 'Bihar government';
  if (h.includes('censusindia')) return 'Census of India';
  if (h.includes('nfhsiips')) return 'IIPS (NFHS)';
  if (h.includes('niti.gov')) return 'NITI Aayog';
  if (h.includes('rbi')) return 'Reserve Bank of India';
  if (h.includes('aai')) return 'Airports Authority of India';
  if (h.includes('prsindia')) return 'PRS Legislative Research';
  if (h.includes('pib')) return 'PIB';
  if (h.includes('shipmin')) return 'Ministry of Ports, Shipping and Waterways';
  if (h.includes('civilaviation')) return 'Ministry of Civil Aviation';
  return h.replace(/^www\./, '');
}

/** Replaces machine keys such as districts.Gaya.air_freight_mt_fy2025_26 inside free text. */
export function cleanText(t: string): string {
  return t
    .replace(/\bGAP\b/g, 'not available')
    .replace(/\bin master\b/gi, 'in the checked data')
    .replace(/\bmaster (baselines?|values?)\b/gi, 'official $1')
    .replace(/\bis_proposal\b/g, 'proposal')
    .replace(/\b(?:districts|state)\.([A-Za-z_ ]+?)\.([a-z0-9_]+)\b/g, (_m, place, key) => {
    const label = METRIC_LABELS(key);
    return `${label} (${place})`;
  });
}
const METRIC_LABELS = (k: string) => metricLabel(k).toLowerCase();
