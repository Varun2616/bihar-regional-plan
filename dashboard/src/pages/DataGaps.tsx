import { useMemo } from 'react';
import { useCore } from '../data/load';
import { usePlans } from '../data/plans';
import { Page } from '../components/ui';
import { StatusTag } from '../components/Status';
import { METRIC_BY_KEY, THEMES } from '../data/metrics';
import { statusOf } from '../data/derive';
import { href } from '../router';
import { useJson } from '../data/load';

interface GapRow { what: string; why: string; where: string; sourceHint?: string }

function clean(s?: string) {
  const t = (s || '').replace(/\s+/g, ' ').trim()
    .replace(/state\.deaths_\*_2024/g, 'the Bihar-level death figures')
    .replace(/projects_and_schemes/g, 'the list of schemes')
    .replace(/\bnot in master\b/gi, 'not in the checked data')
    .replace(/\bmaster nw1_cargo\b/g, 'The NW-1 cargo figure')
    .replace(/\bin master\b/gi, 'in the checked data')
    .replace(/\bmaster\b/gi, 'the checked data');
  return t.charAt(0).toUpperCase() + t.slice(1);
}

export function DataGaps() {
  const { master } = useCore();
  const { data: plans } = usePlans();
  const { data: conn } = useJson<any>('connectivity_aviation_waterways.json');

  const groups = useMemo(() => {
    const by: Record<string, GapRow[]> = {};
    const names = Object.keys(master.districts);
    const keys = new Set<string>();
    for (const d of names) for (const [k, e] of Object.entries<any>(master.districts[d])) if (e && typeof e === 'object' && e.status === 'GAP') keys.add(k);
    for (const k of keys) {
      const missing = names.filter((d) => statusOf(master.districts[d][k]) === 'gap');
      const sample = master.districts[missing[0]][k];
      const th = METRIC_BY_KEY[k]?.theme ?? 'Other';
      (by[th] ||= []).push({
        what: clean(METRIC_BY_KEY[k]?.label ?? sample.metric),
        why: clean(sample.reason),
        where: missing.length === names.length ? 'All 38 districts' : missing.join(' and '),
        sourceHint: clean(sample.recommended_source),
      });
    }
    return by;
  }, [master]);

  const planGaps = useMemo(() => {
    if (!plans) return [] as GapRow[];
    const rows: GapRow[] = [];
    for (const g of plans.gaps.north) rows.push({ what: clean(g.metric), why: '', where: clean(g.intended_granularity), sourceHint: clean(g.recommended_source) });
    for (const g of plans.gaps.south.not_in_master_at_all) rows.push({ what: clean(g.item), why: clean(g.note), where: 'South and central Bihar', sourceHint: '' });
    return rows;
  }, [plans]);

  const connGaps: GapRow[] = conn ? conn.gaps.map((g: any) => ({ what: clean(g.metric), why: clean(g.why_missing), where: 'Bihar', sourceHint: clean(g.recommended_official_source) })) : [];

  const order = [...THEMES as readonly string[], 'Other'];
  return (
    <Page title="Data gaps" intro={<p>What the plan needs but official sources did not provide, and why. Each gap is shown as <StatusTag status="gap" /> across the site. Nothing here was estimated, so the plan's targets are weaker where these are missing.</p>}>
      <section aria-labelledby="dg-d">
        <h2 id="dg-d">District figures that are missing</h2>
        <p className="muted">Most of these are published only for Bihar as a whole. The master data set holds the Bihar-level figure where one exists.</p>
        {order.filter((t) => groups[t]).map((t) => (
          <div key={t} className="gap-group">
            <h3>{t}</h3>
            <div className="tbl-wrap">
              <table className="tbl tbl-small tbl-gaps">
                <thead><tr><th>Missing figure</th><th>Where</th><th>Why it is missing</th><th>Where it could come from</th></tr></thead>
                <tbody>
                  {groups[t].map((g) => (<tr key={g.what}><th scope="row">{g.what}</th><td>{g.where}</td><td>{g.why}</td><td>{g.sourceHint}</td></tr>))}
                </tbody>
              </table>
            </div>
          </div>
        ))}
      </section>

      <section aria-labelledby="dg-p">
        <h2 id="dg-p">Needed for the division plans</h2>
        <div className="tbl-wrap">
          <table className="tbl tbl-small">
            <thead><tr><th>Missing figure</th><th>Level needed or note</th><th>Where it could come from</th></tr></thead>
            <tbody>{planGaps.map((g, i) => (<tr key={i}><th scope="row">{g.what}</th><td>{g.why || g.where}</td><td>{g.sourceHint}</td></tr>))}</tbody>
          </table>
        </div>
      </section>

      <section aria-labelledby="dg-c">
        <h2 id="dg-c">Needed for airports, rivers, rail and buses</h2>
        <div className="tbl-wrap">
          <table className="tbl tbl-small">
            <thead><tr><th>Missing figure</th><th>Why it is missing</th><th>Where it could come from</th></tr></thead>
            <tbody>{connGaps.map((g, i) => (<tr key={i}><th scope="row">{g.what}</th><td>{g.why}</td><td>{g.sourceHint}</td></tr>))}</tbody>
          </table>
        </div>
        <p className="muted small">See <a href={href('connectivity')}>connectivity</a> for the airport table, where existing runway, ICAO code and capacity are marked as not obtained.</p>
      </section>
    </Page>
  );
}
