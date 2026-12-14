import { useMemo } from 'react';
import { useCore } from '../data/load';
import { usePlans, type Kpi, type Plan, type Scheme } from '../data/plans';
import { buildMapGeo } from '../data/mapgeo';
import { DistrictMap } from '../components/DistrictMap';
import { Crumbs, ErrorBox, Loading, Page } from '../components/ui';
import { Cite, Proposal, ProposedTag, StatusTag } from '../components/Status';
import { EvidenceFold } from '../components/Evidence';
import { HBars } from '../components/Charts';
import { dEntry, numeric, sumOver } from '../data/derive';
import { fmtNum, formatEntry, formatValue, humanize, yearText } from '../data/format';
import { METRIC_BY_KEY } from '../data/metrics';
import { href } from '../router';
import type { Entry } from '../data/types';

const oneLine = (t: string) => {
  const cut = t.search(/[:;.]/);
  const s = cut > 12 && cut < 110 ? t.slice(0, cut) : t.length > 110 ? t.slice(0, 107).replace(/\s+\S*$/, '') + '…' : t;
  return s;
};

function divisionFigures(master: any, districts: string[]) {
  const total = Object.keys(master.districts);
  const pop = sumOver(master, districts, 'population_census_2011');
  const out = sumOver(master, districts, 'gddp_current');
  const outAll = sumOver(master, total, 'gddp_current');
  const popAll = sumOver(master, total, 'population_census_2011');
  return { pop, out, share: out !== null && outAll ? (out / outAll) * 100 : null, popShare: pop !== null && popAll ? (pop / popAll) * 100 : null };
}

export function Divisions() {
  const { master, geo } = useCore();
  const { data: plans, error } = usePlans();
  const mg = useMemo(() => buildMapGeo(geo), [geo]);
  const names = Object.keys(master.divisions);
  const popSrc = dEntry(master, 'Patna', 'population_census_2011');
  const outSrc = dEntry(master, 'Patna', 'gddp_current');
  return (
    <Page title="Divisions" intro={<p>Bihar has {names.length} divisions. The commission proposes one hub city in each. Each card shows facts from official data and the proposed hub.</p>}>
      {error && <ErrorBox error={error} />}
      <ul className="div-grid">
        {names.map((n) => {
          const f = divisionFigures(master, master.divisions[n].districts);
          const p = plans?.plans[n];
          return (
            <li key={n}>
              <a className="div-card" href={href('divisions/' + n)}>
                <div className="div-card-map" aria-hidden="true">
                  <DistrictMap geo={mg} compact label="" highlightDivision={n} fill={(d) => (master.districts[d].division === n ? '#145974' : '#e8ebee')} />
                </div>
                <div className="div-card-body">
                  <h2>{n} division</h2>
                  <p className="div-anchor">{p ? <>Hub city: <strong>{p.anchor}</strong></> : <Loading what="" />}</p>
                  {p && <p className="div-ident"><ProposedTag /> {oneLine(p.identity)}</p>}
                  <dl className="mini-figs">
                    <div><dt>Districts</dt><dd>{master.divisions[n].n}</dd></div>
                    <div><dt>People ({popSrc?.year})</dt><dd>{f.pop !== null ? formatValue(f.pop, 'persons', '') : 'Not available'}</dd></div>
                    <div><dt>Share of Bihar's output ({outSrc?.year})</dt><dd>{f.share !== null ? fmtNum(f.share, 1) + '%' : 'Not available'}</dd></div>
                  </dl>
                </div>
              </a>
            </li>
          );
        })}
      </ul>
      <p className="muted small">People and output are added up from the district figures ({popSrc && <Cite e={popSrc} />}; {outSrc && <Cite e={outSrc} />}). Rates are never averaged.</p>
    </Page>
  );
}

const ACR: Record<string, string> = { imc: 'IMC', akic: 'AKIC', udan: 'UDAN', pmgsy: 'PMGSY', edfc: 'EDFC', ebus: 'e-bus', nw: 'NW', mgnrega: 'MGNREGA', nh: 'NH', sc: 'SC', iti: 'ITI', phase2: 'phase 2', phase1: 'phase 1' };
function schemeTitle(id: string) {
  const words = id.split('_').map((w) => ACR[w] ?? w);
  const t = words.join(' ');
  return t.charAt(0).toUpperCase() + t.slice(1);
}

function SchemeCard({ s, tone }: { s: Scheme; tone: 'running' | 'announced' }) {
  return (
    <li className={'scheme scheme-' + tone}>
      <h4>{schemeTitle(s.id)}</h4>
      {s.relevance && <p className="muted small">{s.relevance}</p>}
      <blockquote>{s.evidence_text}</blockquote>
      <p className="small"><Cite org={s.source_org} doc={s.document} url={s.url} page={s.page} label={`${s.document ?? s.source_org}`} /></p>
    </li>
  );
}

function kpiFmt(v: any, unit?: string) {
  if (v === undefined || v === null) return '';
  if (typeof v === 'string') return v;
  if (unit === 'ratio') return v.toFixed(2);
  return formatValue(Math.round(v * 100) / 100, unit);
}

function KpiBlock({ k }: { k: Kpi }) {
  const years = ['2031', '2036', '2041', '2047'];
  return (
    <article className="kpi">
      <h4>{k.label}</h4>
      {k.unitHint && <p className="muted small">{k.unitHint}</p>}
      {k.rows.length > 0 && (
        <div className="tbl-wrap">
          <table className="tbl tbl-kpi">
            <thead>
              <tr>
                <th rowSpan={2}>District</th>
                <th rowSpan={2} className="num">Today</th>
                <th colSpan={4} className="target-head">Target year, proposed by this commission</th>
              </tr>
              <tr>{years.map((y) => <th key={y} className="num target-sub">{y}</th>)}</tr>
            </thead>
            <tbody>
              {k.rows.map((r) => (
                <tr key={r.name}>
                  <th scope="row">{r.name}</th>
                  <td className="num">{kpiFmt(r.base, r.baseUnit)} <span className="muted small">{r.baseYear ? yearText({ year: r.baseYear } as any) : ''}{r.baseUrl && <> <Cite url={r.baseUrl} org={r.baseOrg} page={r.basePage} label="source" /></>}</span></td>
                  {years.map((y) => <td key={y} className="num target-cell">{r.targets.note && y === '2031' ? <span className="muted small">{r.name === 'Patna' ? 'comparison point' : r.targets.note}</span> : kpiFmt(r.targets[y], r.baseUnit)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {k.baselineText && <p>Today: {k.baselineText}</p>}
      {k.baselineGap && <p><StatusTag status="gap" /> No official baseline: {k.baselineGap}</p>}
      {k.byYear && Object.keys(k.byYear).length > 0 && (
        <dl className="by-year target-cell">
          {Object.entries(k.byYear).map(([y, t]) => (<div key={y}><dt>{y}</dt><dd>{typeof t === 'number' ? fmtNum(t) : String(t)}</dd></div>))}
        </dl>
      )}
      {k.rule && !/^[a-z_]+$/.test(k.rule) && <p className="muted small">How targets are set: {k.rule}</p>}
      {k.note && <p className="muted small">{k.note}</p>}
    </article>
  );
}

const COMPARE = [
  { key: 'population_census_2011', label: 'People' },
  { key: 'per_capita_gddp_current', label: 'Output per person' },
  { key: 'mpi_headcount', label: 'In poverty' },
  { key: 'stunting_u5', label: 'Children stunted' },
  { key: 'women_10plus_years_schooling_15_49', label: 'Women, 10+ years school' },
  { key: 'urban_share', label: 'Urban share' },
  { key: 'flood_affected_2025_season', label: 'Flooded 2025' },
];

export function DivisionPage({ name }: { name: string }) {
  const { master, geo } = useCore();
  const { data: plans, error } = usePlans();
  const mg = useMemo(() => buildMapGeo(geo), [geo]);
  const div = master.divisions[name];
  if (!div) return <Page title="Division not found"><p>There is no division called {name}. <a href={href('divisions')}>See all divisions</a>.</p></Page>;
  const plan: Plan | undefined = plans?.plans[name];
  const f = divisionFigures(master, div.districts);
  const popE = dEntry(master, div.districts[0], 'population_census_2011') as Entry;
  const outE = dEntry(master, div.districts[0], 'gddp_current') as Entry;
  const maxPc = Math.max(...div.districts.map((d) => numeric(dEntry(master, d, 'per_capita_gddp_current')) ?? 0));

  return (
    <Page title={`${name} division`} wide>
      <Crumbs items={[{ label: 'Divisions', to: href('divisions') }, { label: name }]} />
      <div className="div-head">
        <div className="div-head-main">
          <p className="lead-line">{plan ? <>Proposed hub city: <strong>{plan.anchor}</strong>. </> : null}Districts: {div.districts.map((d, i) => (<span key={d}>{i > 0 && ', '}<a href={href('districts/' + d)}>{d}</a></span>))}.</p>
          <dl className="fig-strip">
            <div><dt>Districts</dt><dd>{div.n}</dd></div>
            <div><dt>People, {popE?.year}</dt><dd>{f.pop !== null ? formatValue(f.pop, 'persons', '') : 'Not available'}</dd><dd className="src"><Cite e={popE} /> <StatusTag entry={popE} /></dd></div>
            <div><dt>Output, {outE?.year}</dt><dd>{f.out !== null ? formatValue(f.out, 'INR_lakh') : 'Not available'}</dd><dd className="src"><Cite e={outE} /> <StatusTag entry={outE} /></dd></div>
            <div><dt>Share of Bihar's output</dt><dd>{f.share !== null ? fmtNum(f.share, 1) + '%' : 'Not available'}</dd><dd className="src">Compared with {f.popShare !== null ? fmtNum(f.popShare, 1) : ''}% of the people</dd></div>
          </dl>
          <p className="muted small">Division totals add up the district figures. Rates are never averaged.</p>
        </div>
        <div className="div-head-map">
          <DistrictMap geo={mg} compact label={`Map showing the districts of ${name} division`} highlightDivision={name} fill={(d) => (master.districts[d].division === name ? '#145974' : '#e8ebee')} />
        </div>
      </div>

      {error && <ErrorBox error={error} />}
      {!plan && !error && <Loading what="the plan for this division" />}

      <section aria-labelledby="cmp-h">
        <h2 id="cmp-h">Districts side by side</h2>
        <div className="tbl-wrap">
          <table className="tbl" data-testid="compare-table">
            <thead><tr><th>District</th>{COMPARE.map((c) => <th key={c.key} className={c.key === 'per_capita_gddp_current' ? '' : 'num'}>{c.label}</th>)}</tr></thead>
            <tbody>
              {div.districts.map((d) => (
                <tr key={d}>
                  <th scope="row"><a href={href('districts/' + d)}>{d}</a></th>
                  {COMPARE.map((c) => {
                    const e = dEntry(master, d, c.key);
                    if (c.key === 'per_capita_gddp_current') {
                      const v = numeric(e);
                      return (<td key={c.key} className="pc-cell"><span className="pc-bar" style={{ width: `${v ? (v / maxPc) * 100 : 0}%` }} /><span className="pc-val">{formatEntry(e)}</span></td>);
                    }
                    return <td key={c.key} className="num">{formatEntry(e, c.key === 'population_census_2011' ? '' : METRIC_BY_KEY[c.key]?.unitText)}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted small">Official data, one figure per district. Years and sources: {COMPARE.map((c, i) => { const e = dEntry(master, div.districts[0], c.key) as Entry; return <span key={c.key}>{i > 0 && '; '}{c.label.toLowerCase()} {yearText(e)} (<Cite e={e} />)</span>; })}.</p>
      </section>

      {plan && (
        <>
          <section aria-labelledby="id-h">
            <h2 id="id-h">What the commission proposes this division becomes</h2>
            <Proposal title={`${plan.anchor} as the hub`}>
              <p>{plan.identity}</p>
              {plan.anchorBasis && <p className="muted small">Why this city: {plan.anchorBasis}</p>}
              {plan.secondary.length > 0 && (
                <>
                  <h4>Other towns with a role</h4>
                  <ul className="plain">{plan.secondary.map((s) => <li key={s.node}><strong>{s.node}</strong>: {s.role}</li>)}</ul>
                </>
              )}
              {plan.unverified.length > 0 && (
                <div className="caveat"><StatusTag status="gap" /> Not confirmed by official data:<ul className="plain">{plan.unverified.map((u) => <li key={u}>{u}</li>)}</ul></div>
              )}
              <EvidenceFold items={plan.anchorEvidence} label="Figures behind the choice of hub" />
            </Proposal>
          </section>

          <section aria-labelledby="con-h">
            <h2 id="con-h">Main constraints, with the evidence</h2>
            <ul className="constraints">
              {plan.constraints.map((c, i) => (
                <li key={i}>
                  <p className="constraint-title">{c.title}</p>
                  {c.text && <p>{c.text}</p>}
                  <EvidenceFold items={c.evidence} />
                </li>
              ))}
            </ul>
            <p className="muted small">The constraints are read from official figures. Which ones matter most is a judgement by the commission.</p>
          </section>

          <section aria-labelledby="now-h">
            <h2 id="now-h">What exists today, what is announced, what is proposed</h2>
            <div className="three-col">
              <div>
                <h3>Running today <StatusTag status="official" /></h3>
                {plan.running.length ? <ul className="schemes">{plan.running.map((s) => <SchemeCard key={s.id} s={s} tone="running" />)}</ul> : <p className="muted">No scheme confirmed as running for this division in the sources collected.</p>}
              </div>
              <div>
                <h3>Announced, not yet running</h3>
                {plan.announced.length ? <ul className="schemes">{plan.announced.map((s) => <SchemeCard key={s.id} s={s} tone="announced" />)}</ul> : <p className="muted">None found in the sources collected.</p>}
                {plan.toVerify.length > 0 && (
                  <details className="fold">
                    <summary>Named for follow-up, not confirmed ({plan.toVerify.length})</summary>
                    <ul className="plain">{plan.toVerify.map((t, i) => <li key={i}>{t.item}</li>)}</ul>
                    <p className="muted small">These could not be checked in official documents, so the site does not claim they exist or work.</p>
                  </details>
                )}
              </div>
            </div>
            <h3>Proposed by this commission</h3>
            <div className="proposal-list">
              {plan.proposals.map((p, i) => (
                <Proposal key={i} title={p.domain ? humanize(p.domain) : undefined}>
                  <p>{p.text}</p>
                  {p.rationale && <p className="muted small">Why: {p.rationale}</p>}
                  <EvidenceFold items={p.evidence} />
                </Proposal>
              ))}
            </div>
          </section>

          <section aria-labelledby="kpi-h">
            <h2 id="kpi-h">Targets, from today's figure to each target year</h2>
            <p className="muted">Today's figures are official data. Targets are proposed by this commission and are arithmetic on today's figures, not forecasts.</p>
            <div className="kpis">{plan.kpis.map((k, i) => <KpiBlock key={i} k={k} />)}</div>
          </section>

          <section aria-labelledby="ms-h">
            <h2 id="ms-h">Milestones</h2>
            <ol className="timeline">
              {plan.milestones.map((m) => (
                <li key={m.year}>
                  <div className="tl-year">{m.year}</div>
                  <div className="tl-body">
                    <ProposedTag />
                    <ul className="plain">{m.items.map((it, i) => <li key={i}>{it}</li>)}</ul>
                    {m.closure !== undefined && <p className="muted small">Gap to the best district closed by then: {fmtNum(m.closure * 100, 0)}%</p>}
                  </div>
                </li>
              ))}
            </ol>
          </section>
        </>
      )}
    </Page>
  );
}
