// Turns the two strategy files (which use slightly different layouts) into one shape for the pages.
import { useEffect, useState } from 'react';
import { loadJson } from './load';
import { cleanText } from './format';

export interface Evidence {
  key?: string; district?: string; value?: any; unit?: string; year?: string; url?: string;
  page?: number | null; status?: string; source_org?: string; document?: string;
}
export interface Scheme {
  id: string; evidence_text: string; source_org?: string; document?: string; url?: string; page?: number | null;
  stage?: string; relevance?: string; stage_basis?: string;
}
export interface KpiRow {
  name: string;
  base?: any; baseUnit?: string; baseYear?: string; baseUrl?: string; basePage?: number | null; baseOrg?: string; baseDoc?: string;
  targets: Record<string, any>;
}
export interface Kpi {
  label: string; rule?: string; note?: string; direction?: string;
  rows: KpiRow[]; byYear?: Record<string, any>; baselineText?: string; unitHint?: string; metricKey?: string;
  baselineGap?: string;
}
export interface Constraint { title: string; text?: string; evidence: Evidence[]; }
export interface Proposal { id?: string; domain?: string; text: string; rationale?: string; evidence: Evidence[]; }
export interface Milestone { year: string; items: string[]; closure?: number }
export interface Plan {
  name: string; source: 'north' | 'south';
  anchor: string; anchorBasis?: string; anchorEvidence: Evidence[];
  secondary: { node: string; role: string }[];
  identity: string; unverified: string[];
  constraints: Constraint[];
  running: Scheme[]; announced: Scheme[]; toVerify: { item: string; note?: string }[];
  proposals: Proposal[]; kpis: Kpi[]; milestones: Milestone[];
}
export interface PlanSet {
  plans: Record<string, Plan>;
  southSummary: any; northSummary: any; mechanisms: any;
  southMeta: any; northMeta: any;
  gaps: { north: any[]; south: any };
}

const yearOf = (k: string) => k.slice(0, 4);

function normScheme(s: any): Scheme {
  return {
    id: s.scheme, evidence_text: s.evidence_text, source_org: s.source_org, document: s.document, url: s.url,
    page: s.page, stage: s.stage, relevance: s.relevance_to_division, stage_basis: s.stage_basis,
  };
}

function normKpi(k: any, source: 'north' | 'south'): Kpi {
  const out: Kpi = { label: k.kpi || k.label, rows: [], metricKey: k.metric_key, direction: k.direction, note: k.note || k.stretch_note };
  const t = k.targets || {};
  out.rule = t.method || k.target_rule?.text || t.basis;
  const ratioMode = /ratio to Patna/i.test(out.label || '');
  if (source === 'south') {
    if (k.baseline && k.metric_key && !('value' in k.baseline)) {
      for (const [name, ev] of Object.entries<any>(k.baseline)) {
        const tg = t[name] || {};
        const targets: Record<string, any> = {};
        for (const y of ['2031', '2036', '2041', '2047']) if (tg[y] !== undefined) targets[y] = tg[y];
        const useRatio = ratioMode && ev.derived_ratio_to_patna !== undefined;
        out.rows.push({
          name, base: useRatio ? ev.derived_ratio_to_patna : ev.value, baseUnit: useRatio ? 'ratio' : ev.unit,
          baseYear: ev.year, baseUrl: ev.url, basePage: ev.page, baseOrg: ev.source_org, targets: tg.rule ? { note: 'reference district' } : targets,
        });
      }
      if (ratioMode) out.unitHint = 'Ratio to Patna district (Patna = 1)';
    } else {
      const b = k.baseline || {};
      if (typeof b.value === 'number') out.baselineText = `${b.value}${b.year ? ' (' + b.year + ')' : ''}`;
      else if (b.derived_ratio_pct !== undefined) out.baselineText = `${b.derived_ratio_pct}% (${b.label || 'derived'})`;
      const by: Record<string, any> = {};
      for (const y of ['2031', '2036', '2041', '2047']) if (t[y] !== undefined) by[y] = t[y];
      out.byYear = by;
    }
  } else {
    const base = k.baseline;
    if (Array.isArray(base)) {
      const vy = t.values_by_year || {};
      for (const ev of base) {
        const targets: Record<string, any> = {};
        for (const y of Object.keys(vy)) {
          const v = vy[y];
          if (v && typeof v === 'object' && ev.district in v) targets[y] = v[ev.district];
        }
        out.rows.push({
          name: ev.district, base: ev.value, baseUnit: ev.unit, baseYear: ev.year, baseUrl: ev.url, basePage: ev.page, baseOrg: ev.source_org, targets,
        });
      }
      const text: Record<string, any> = {};
      for (const y of Object.keys(vy)) if (typeof vy[y] !== 'object') text[y] = vy[y];
      if (Object.keys(text).length) out.byYear = text;
      if (k.benchmark) out.note = `Benchmark: ${k.benchmark.district}, ${k.benchmark.value} (${k.benchmark.basis})`;
      if (k.gap_to_close?.status === 'GAP') out.baselineGap = k.gap_to_close.metric + (k.gap_to_close.note ? ' - ' + k.gap_to_close.note : '');
    } else if (base && base.passengers) {
      out.rows.push({
        name: base.passengers.district + ' airport, passengers', base: base.passengers.value, baseUnit: base.passengers.unit,
        baseYear: base.passengers.year, baseUrl: base.passengers.url, basePage: base.passengers.page, baseOrg: base.passengers.source_org,
        targets: t.passengers_by_year || {},
      });
      if (base.freight_mt) {
        out.rows.push({
          name: base.freight_mt.district + ' airport, freight', base: base.freight_mt.value, baseUnit: base.freight_mt.unit,
          baseYear: base.freight_mt.year, baseUrl: base.freight_mt.url, basePage: base.freight_mt.page, baseOrg: base.freight_mt.source_org,
          targets: typeof t.freight_by_year === 'object' ? t.freight_by_year : {},
        });
        if (typeof t.freight_by_year === 'string') out.note = t.freight_by_year;
      }
    } else {
      if (base?.status === 'GAP') out.baselineGap = `${base.metric}: no official figure obtained`;
      out.byYear = t.values_by_year || {};
    }
  }
  return out;
}

function cleanDeep<T>(o: T, skip = new Set(['key', 'url', 'district', 'source_org', 'document'])): T {
  if (typeof o === 'string') return cleanText(o) as any;
  if (Array.isArray(o)) return o.map((x) => cleanDeep(x, skip)) as any;
  if (o && typeof o === 'object') {
    const r: any = {};
    for (const [k, v] of Object.entries(o)) r[k] = skip.has(k) ? v : cleanDeep(v, skip);
    return r;
  }
  return o;
}

function normPlan(name: string, d0: any, source: 'north' | 'south'): Plan {
  const d = cleanDeep(d0);
  const anchorIsObj = typeof d.anchor_city === 'object';
  const ms: Milestone[] = Object.entries<any>(d.milestones || {}).map(([k, v]) => ({
    year: yearOf(k),
    items: v.deliverables || v.items || [],
    closure: v.kpi_gap_closure_fraction?.value,
  }));
  return {
    name, source,
    anchor: anchorIsObj ? d.anchor_city.city : d.anchor_city,
    anchorBasis: anchorIsObj ? d.anchor_city.basis : undefined,
    anchorEvidence: anchorIsObj ? d.anchor_city.evidence || [] : [],
    secondary: (d.secondary_nodes || []).map((n: any) => ({ node: n.node, role: n.role })),
    identity: d.identity?.text || '',
    unverified: d.identity?.unverified_premises || [],
    constraints: (d.binding_constraints || []).map((c: any) => ({
      title: c.title || c.constraint, text: c.finding || (c.title ? undefined : undefined), evidence: c.evidence || [],
    })),
    running: (d.existing_schemes_verified || []).map(normScheme),
    announced: (d.announced_not_operational || []).map(normScheme),
    toVerify: (d.existing_schemes_to_verify || []).map((x: any) => ({ item: x.item, note: x.note })),
    proposals: (d.missing_interventions || []).map((p: any) => ({
      id: p.id, domain: p.domain, text: p.text, rationale: p.rationale, evidence: p.evidence || [],
    })),
    kpis: (d.kpis || []).map((k: any) => normKpi(k, source)),
    milestones: ms,
  };
}

let cached: Promise<PlanSet> | null = null;
export function loadPlans(): Promise<PlanSet> {
  if (!cached) {
    cached = Promise.all([loadJson('strategy_north_bihar.json'), loadJson('strategy_south_central_bihar.json')]).then(([n, s]) => {
      const plans: Record<string, Plan> = {};
      for (const [k, v] of Object.entries<any>(n.divisions)) plans[k] = normPlan(k, v, 'north');
      for (const [k, v] of Object.entries<any>(s.divisions)) plans[k] = normPlan(k, v, 'south');
      return {
        plans, southSummary: s.south_central_summary, northSummary: n.north_summary, mechanisms: n.regional_mechanisms,
        southMeta: s._meta, northMeta: n._meta, gaps: { north: n.data_gaps, south: s.data_gaps },
      };
    });
    cached.catch(() => { cached = null; });
  }
  return cached;
}

export function usePlans(): { data?: PlanSet; error?: string } {
  const [st, setSt] = useState<{ data?: PlanSet; error?: string }>({});
  useEffect(() => {
    let live = true;
    loadPlans().then((data) => live && setSt({ data }), (e) => live && setSt({ error: String(e.message || e) }));
    return () => { live = false; };
  }, []);
  return st;
}
