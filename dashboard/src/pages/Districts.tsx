import { useMemo, useState } from 'react';
import { useCore } from '../data/load';
import { buildMapGeo } from '../data/mapgeo';
import { DistrictMap } from '../components/DistrictMap';
import { DistrictFigures } from '../components/DistrictDetail';
import { Crumbs, Page } from '../components/ui';
import { Cite } from '../components/Status';
import { dEntry, numeric } from '../data/derive';
import { formatEntry, yearText } from '../data/format';
import { METRIC_BY_KEY } from '../data/metrics';
import { href } from '../router';
import type { Entry } from '../data/types';

const COLS: { key: string; label: string }[] = [
  { key: 'population_census_2011', label: 'People' },
  { key: 'per_capita_gddp_current', label: 'Output per person' },
  { key: 'mpi_headcount', label: 'In poverty' },
  { key: 'women_10plus_years_schooling_15_49', label: 'Women, 10+ years school' },
  { key: 'stunting_u5', label: 'Children stunted' },
  { key: 'urban_share', label: 'Urban share' },
  { key: 'flood_affected_2025_season', label: 'Flooded 2025' },
];

export function Districts() {
  const { master } = useCore();
  const [q, setQ] = useState('');
  const [sort, setSort] = useState<{ key: string; dir: 1 | -1 }>({ key: 'name', dir: 1 });
  const names = Object.keys(master.districts);

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const list = names.filter((n) => !needle || n.toLowerCase().includes(needle) || master.districts[n].division.toLowerCase().includes(needle));
    const val = (n: string): any => {
      if (sort.key === 'name') return n;
      if (sort.key === 'division') return master.districts[n].division;
      return numeric(dEntry(master, n, sort.key));
    };
    return list.sort((a, b) => {
      const va = val(a), vb = val(b);
      if (va === null && vb === null) return 0;
      if (va === null) return 1;
      if (vb === null) return -1;
      return (va < vb ? -1 : va > vb ? 1 : 0) * sort.dir;
    });
  }, [master, names, q, sort]);

  const th = (key: string, label: string, num?: boolean) => (
    <th aria-sort={sort.key === key ? (sort.dir === 1 ? 'ascending' : 'descending') : 'none'} className={num ? 'num' : ''}>
      <button className="sort" onClick={() => setSort((s) => (s.key === key ? { key, dir: (-s.dir as 1 | -1) } : { key, dir: key === 'name' || key === 'division' ? 1 : -1 }))}>
        {label}<span aria-hidden="true" className="arrow">{sort.key === key ? (sort.dir === 1 ? ' ▲' : ' ▼') : ''}</span>
      </button>
    </th>
  );

  return (
    <Page title="Districts" intro={<p>All {names.length} districts with the main official figures. Select a column heading to sort. Select a district to see everything known about it.</p>} wide>
      <div className="table-tools">
        <label htmlFor="dsearch">Search by district or division</label>
        <input id="dsearch" name="district-search" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="For example, Gaya or Kosi" autoComplete="off" />
        <span className="muted" role="status" data-testid="row-count">{rows.length} of {names.length} districts</span>
      </div>
      <div className="tbl-wrap">
        <table className="tbl tbl-zebra" data-testid="districts-table">
          <thead>
            <tr>{th('name', 'District')}{th('division', 'Division')}{COLS.map((c) => th(c.key, c.label, true))}</tr>
          </thead>
          <tbody>
            {rows.map((n) => (
              <tr key={n} data-district-row={n}>
                <th scope="row"><a href={href('districts/' + n)}>{n}</a></th>
                <td><a href={href('divisions/' + master.districts[n].division)}>{master.districts[n].division}</a></td>
                {COLS.map((c) => <td key={c.key} className="num">{formatEntry(dEntry(master, n, c.key), c.key === 'population_census_2011' ? '' : METRIC_BY_KEY[c.key]?.unitText)}</td>)}
              </tr>
            ))}
            {rows.length === 0 && <tr><td colSpan={COLS.length + 2}>No district or division matches "{q}". Clear the search to see all districts.</td></tr>}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        Years and sources: {COLS.map((c, i) => { const e = dEntry(master, names[0], c.key) as Entry; return <span key={c.key}>{i > 0 && '; '}{c.label.toLowerCase()} {yearText(e)} (<Cite e={e} />)</span>; })}.
        Each district page links to the exact document for that district.
      </p>
    </Page>
  );
}

export function DistrictPage({ name }: { name: string }) {
  const { master, geo } = useCore();
  const mg = useMemo(() => buildMapGeo(geo), [geo]);
  if (!master.districts[name]) return <Page title="District not found"><p>There is no district called {name}. <a href={href('districts')}>See all districts</a>.</p></Page>;
  const div = master.districts[name].division;
  return (
    <Page title={name} wide>
      <Crumbs items={[{ label: 'Districts', to: href('districts') }, { label: name }]} />
      <div className="district-layout">
        <div>
          <p className="lead-line">Part of <a href={href('divisions/' + div)}>{div} division</a>. <a href={href('map', { district: name })}>Show on the map</a>.</p>
          <DistrictFigures district={name} />
        </div>
        <aside className="district-aside">
          <DistrictMap geo={mg} compact label={`Location of ${name} district`} selected={name} fill={(d) => (master.districts[d].division === div ? '#b4d4de' : '#eef0f2')} />
        </aside>
      </div>
    </Page>
  );
}
