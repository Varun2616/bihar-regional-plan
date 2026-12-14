import { useMemo, useState } from 'react';
import { useCore, useJson } from '../data/load';
import { buildMapGeo } from '../data/mapgeo';
import { DistrictMap } from '../components/DistrictMap';
import { Overlays } from '../components/Overlays';
import { DistrictFigures, DistrictHeader } from '../components/DistrictDetail';
import { Page } from '../components/ui';
import { Cite, StatusTag } from '../components/Status';
import { METRIC_BY_KEY, THEMES, metricLabel, type Theme } from '../data/metrics';
import { classOf, columnValues, dEntry, mapMetrics, metricEntrySample, quantileBreaks, stateEntry, statusOf } from '../data/derive';
import { formatCompact, formatEntry, formatValue, yearText } from '../data/format';
import { replaceQuery, useRoute } from '../router';
import type { Entry } from '../data/types';

export const RAMP = ['#e3eff3', '#b4d4de', '#7db2c5', '#3f89a3', '#145974'];
const BOOL_COLORS = { yes: '#145974', no: '#e3eff3' };

// Bihar-level figures shown beside each theme (names only; values come from the data).
const STATE_NOTES: Record<string, { group: string; key: string; label: string }[]> = {
  Economy: [
    { group: 'macro_fiscal', key: 'per_capita_nsdp_current', label: 'Output per person, Bihar (net state domestic product)' },
    { group: 'human_capital_labour', key: 'UR_15_59_usual_status', label: 'Unemployment rate, age 15 to 59' },
    { group: 'human_capital_labour', key: 'UR_youth_15_29', label: 'Unemployment rate, age 15 to 29' },
    { group: 'macro_fiscal', key: 'credit_deposit_ratio_sanction', label: 'Bank loans compared with deposits' },
  ],
  Poverty: [{ group: 'health_disasters', key: 'mpi_headcount_state', label: 'People in multidimensional poverty, Bihar' }],
  Education: [
    { group: 'human_capital_labour', key: 'udise_ger_secondary_9_10_total', label: 'Secondary school enrolment (classes 9 and 10)' },
    { group: 'human_capital_labour', key: 'udise_dropout_secondary_9_10_total', label: 'Secondary school dropout rate' },
    { group: 'human_capital_labour', key: 'attainment_15plus_graduate', label: 'Adults (15+) who finished a degree' },
  ],
  Health: [
    { group: 'health_disasters', key: 'imr_srs', label: 'Infant deaths per 1,000 births' },
    { group: 'health_disasters', key: 'mmr_srs', label: 'Mothers who die per 100,000 births' },
    { group: 'human_capital_labour', key: 'tfr_srs', label: 'Children per woman' },
  ],
  Disasters: [
    { group: 'health_disasters', key: 'deaths_lightning_2024', label: 'Deaths from lightning' },
    { group: 'health_disasters', key: 'deaths_heat_sunstroke_2024', label: 'Deaths from heat and sunstroke' },
    { group: 'health_disasters', key: 'deaths_cold_exposure_2024', label: 'Deaths from cold' },
    { group: 'health_disasters', key: 'deaths_flood_ncrb_2024', label: 'Deaths from floods' },
  ],
  Infrastructure: [
    { group: 'geo_infra', key: 'nh_length', label: 'National highway length' },
    { group: 'geo_infra', key: 'rail_route', label: 'Railway route length' },
    { group: 'geo_infra', key: 'per_capita_power_availability', label: 'Electricity available per person' },
    { group: 'geo_infra', key: 'teledensity', label: 'Phone connections per 100 people' },
  ],
  'People and land': [
    { group: 'human_capital_labour', key: 'households_census_2011', label: 'Households' },
    { group: 'geo_infra', key: 'annual_rainfall', label: 'Yearly rainfall' },
  ],
};

export function MapPage() {
  const { master, geo } = useCore();
  const route = useRoute();
  const mg = useMemo(() => buildMapGeo(geo), [geo]);
  const metrics = useMemo(() => mapMetrics(master), [master]);
  const q = route.query;
  const metricKey = metrics.find((m) => m.key === q.get('metric'))?.key ?? 'per_capita_gddp_current';
  const metric = METRIC_BY_KEY[metricKey];
  const district = q.get('district') && master.districts[q.get('district')!] ? q.get('district')! : null;
  const showAir = q.get('airports') === '1';
  const showRiv = q.get('rivers') === '1';
  const conn = useJson<any>(showAir || showRiv ? 'connectivity_aviation_waterways.json' : '');

  const set = (patch: Record<string, string | undefined>) => {
    const cur: Record<string, string | undefined> = { metric: metricKey, district: district ?? undefined, airports: showAir ? '1' : undefined, rivers: showRiv ? '1' : undefined };
    replaceQuery('map', { ...cur, ...patch });
  };

  const sample = metricEntrySample(master, metricKey) as Entry;
  const unitText = metric.unitText;
  const isBool = metric.kind === 'bool';
  const values = useMemo(() => columnValues(master, metricKey), [master, metricKey]);
  const breaks = useMemo(() => (isBool ? [0.5] : quantileBreaks(values.map((v) => v.value), 5)), [values, isBool]);
  const byDistrict = useMemo(() => new Map(values.map((v) => [v.district, v.value])), [values]);
  const nClasses = breaks.length + 1;
  const ramp = isBool ? [BOOL_COLORS.no, BOOL_COLORS.yes] : Array.from({ length: nClasses }, (_, i) => RAMP[Math.round((i * (RAMP.length - 1)) / Math.max(1, nClasses - 1))]);

  const fill = (d: string) => {
    const v = byDistrict.get(d);
    if (v === undefined) return '#f1f2f4';
    return isBool ? (v ? BOOL_COLORS.yes : BOOL_COLORS.no) : ramp[Math.min(ramp.length - 1, classOf(v, breaks))];
  };
  const hatch = (d: string) => !byDistrict.has(d);
  const noData = geo.features.map((f: any) => f.properties.district as string).filter((d: string) => !byDistrict.has(d));

  const edges = useMemo(() => {
    const vs = values.map((v) => v.value);
    return [Math.min(...vs), ...breaks, Math.max(...vs)];
  }, [values, breaks]);

  const legend = isBool
    ? [{ c: BOOL_COLORS.no, t: 'Not on the list' }, { c: BOOL_COLORS.yes, t: 'On the list' }]
    : ramp.map((c, i) => ({ c, t: `${formatCompact(edges[i], sample?.unit)} to ${formatCompact(edges[i + 1], sample?.unit)}` }));

  const tip = (name: string) => {
    const e = dEntry(master, name, metricKey);
    const st = statusOf(e);
    return (
      <>
        <strong>{name}</strong>
        <span className="muted">{master.districts[name].division} division</span>
        <span className="tip-val">{st === 'gap' ? 'Not available' : formatEntry(e, unitText)}</span>
        <span className="muted">{metric.label}{st === 'gap' ? '' : `, ${yearText(e)}`}</span>
      </>
    );
  };

  const ranking = useMemo(() => {
    const names = Object.keys(master.districts);
    return names.map((n) => ({ n, v: byDistrict.get(n) ?? null })).sort((a, b) => (b.v ?? -Infinity) - (a.v ?? -Infinity));
  }, [master, byDistrict]);
  const maxV = Math.max(...values.map((v) => v.value));

  const theme = metric.theme;
  const themeMetrics = metrics.filter((m) => m.theme === theme);
  const themesWithMetrics = THEMES.filter((t) => metrics.some((m) => m.theme === t));

  const stateNotes = (STATE_NOTES[theme] || []).map((n) => ({ ...n, e: stateEntry(master, n.group, n.key) })).filter((n) => n.e);
  const gaps = Object.values(METRIC_BY_KEY).filter((m) => {
    if (m.theme !== theme || m.map) return false;
    const first = dEntry(master, Object.keys(master.districts)[0], m.key);
    return first && statusOf(first) === 'gap';
  });

  const [layerNote] = useState(true);

  return (
    <Page title={`Map of Bihar's ${Object.keys(master.districts).length} districts`} wide mapPage>
      <div className="map-controls">
        <div role="tablist" aria-label="Topic" className="tabs">
          {themesWithMetrics.map((t) => (
            <button key={t} role="tab" aria-selected={t === theme} className={t === theme ? 'tab on' : 'tab'}
              onClick={() => set({ metric: metrics.find((m) => m.theme === t)!.key })}>{t}</button>
          ))}
        </div>
        <div role="radiogroup" aria-label="Measure" className="chips">
          {themeMetrics.map((m) => (
            <button key={m.key} role="radio" aria-checked={m.key === metricKey} className={m.key === metricKey ? 'chip on' : 'chip'}
              onClick={() => set({ metric: m.key })} data-metric-pick={m.key}>{m.label}</button>
          ))}
        </div>
      </div>

      <div className="map-layout">
        <div className="map-main">
          <div className="metric-head">
            <h2>{metric.label}</h2>
            <p className="muted">
              {sample?.denominator ? sample.denominator.replace(/\s*\(DES estimate.*$/, '').replace(/^./, (c: string) => c.toUpperCase()) + '. ' : ''}
              {yearText(sample)}. Source: <Cite e={sample} /> <StatusTag entry={sample} />
            </p>
          </div>
          <DistrictMap
            geo={mg}
            fill={fill}
            hatch={hatch}
            selected={district}
            onSelect={(d) => set({ district: d === district ? undefined : d })}
            tip={tip}
            divisionLabels
            label={`Map of Bihar's districts coloured by ${metric.label}`}
            overlay={conn.data ? <Overlays geo={mg} layers={{ airports: showAir, rivers: showRiv }} data={conn.data} /> : null}
          />
          <div className="legend" data-testid="legend">
            <ul>
              {legend.map((l) => (<li key={l.t}><span className="sw" style={{ background: l.c }} />{l.t}</li>))}
              {noData.length > 0 && <li><span className="sw sw-hatch" />Not available ({noData.join(', ')})</li>}
            </ul>
            <p className="muted small">Darker means a higher value. Each shade holds about the same number of districts. Thick lines are division borders.</p>
          </div>
          <div className="toggles">
            <label><input type="checkbox" checked={showAir} onChange={(e) => set({ airports: e.target.checked ? '1' : undefined })} /> Show airports</label>
            <label><input type="checkbox" checked={showRiv} onChange={(e) => set({ rivers: e.target.checked ? '1' : undefined })} /> Show the NW-1 and NW-37 rivers</label>
            {(showAir || showRiv) && layerNote && <span className="muted small">Positions are schematic, not surveyed. Hollow circles are airports that do not exist yet.</span>}
          </div>
        </div>

        <aside className="map-side" aria-label="District details">
          <div className="side-find">
            <label htmlFor="find">Find a district</label>
            <select id="find" name="district" value={district ?? ''} onChange={(e) => set({ district: e.target.value || undefined })}>
              <option value="">Choose a district</option>
              {Object.keys(master.districts).sort().map((d) => <option key={d}>{d}</option>)}
            </select>
          </div>
          {district ? (
            <div className="side-detail" data-testid="district-panel">
              <button className="linklike" onClick={() => set({ district: undefined })}>Back to ranking</button>
              <DistrictHeader district={district} />
              <DistrictFigures district={district} compact />
              <p><a href={`#/districts/${encodeURIComponent(district)}`}>Open the full page for {district}</a></p>
            </div>
          ) : (
            <div className="side-rank">
              <h3>All districts, highest first</h3>
              <ol className="rank-list">
                {ranking.map((r) => (
                  <li key={r.n}>
                    <button onClick={() => set({ district: r.n })}>
                      <span className="rl-name">{r.n}</span>
                      <span className="rl-track">{r.v !== null && <span className="rl-bar" style={{ width: `${isBool ? (r.v ? 100 : 6) : Math.max(2, (r.v / maxV) * 100)}%`, background: fill(r.n) === '#e3eff3' ? '#b4d4de' : fill(r.n) }} />}</span>
                      <span className="rl-val">{r.v === null ? 'Not available' : isBool ? (r.v ? 'Yes' : 'No') : formatValue(r.v, sample?.unit, unitText)}</span>
                    </button>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </aside>
      </div>

      {(stateNotes.length > 0 || gaps.length > 0) && (
        <section className="state-note" aria-labelledby="sn-h">
          <h2 id="sn-h">{theme}: figures that exist only for Bihar as a whole</h2>
          <p className="muted">These are not shown on the map because the source does not publish them for districts. They are not split between districts.</p>
          {stateNotes.length > 0 && (
            <table className="tbl">
              <thead><tr><th>Figure</th><th className="num">Value</th><th>Year</th><th>Source</th><th>Status</th></tr></thead>
              <tbody>
                {stateNotes.map((n) => (
                  <tr key={n.key}>
                    <td>{n.label}</td>
                    <td className="num">{formatEntry(n.e as Entry)}{(n.e as Entry).india_value !== undefined && (n.e as Entry).india_value !== null && <span className="muted"> (India: {formatValue((n.e as Entry).india_value, (n.e as Entry).unit)})</span>}</td>
                    <td>{yearText(n.e as Entry)}</td>
                    <td><Cite e={n.e as Entry} /></td>
                    <td><StatusTag entry={n.e as Entry} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {gaps.length > 0 && (
            <p className="gap-line"><StatusTag status="gap" /> No official district figure exists for: {gaps.map((g) => g.label.toLowerCase()).join('; ')}. See <a href="#/data-gaps">data gaps</a>.</p>
          )}
        </section>
      )}
    </Page>
  );
}
