import { useMemo, useState } from 'react';
import { useCore, useJson } from '../data/load';
import { buildMapGeo } from '../data/mapgeo';
import { DistrictMap } from '../components/DistrictMap';
import { Overlays, airportKind, shortAirport } from '../components/Overlays';
import { Loading, ErrorBox, Page } from '../components/ui';
import { Cite, Proposal, ProposedTag, StatusTag } from '../components/Status';
import { dEntry, stateEntry } from '../data/derive';
import { fmtNum, formatEntry, formatValue } from '../data/format';
import type { Entry } from '../data/types';
import { href } from '../router';

const ICAO_NOTE_HEAD = 'Existing runway length, ICAO code and terminal capacity were not obtained';

export function Connectivity() {
  const { master, geo } = useCore();
  const { data: c, error } = useJson<any>('connectivity_aviation_waterways.json');
  const mg = useMemo(() => buildMapGeo(geo), [geo]);
  const [layer, setLayer] = useState<'rail' | 'bus'>('rail');

  return (
    <Page title="Connectivity" intro={<p>Rivers, airports, rail and buses. For each, the table separates what official sources confirm today from what the commission proposes. Map lines and points are schematic.</p>} wide>
      {error && <ErrorBox error={error} />}
      {!c && !error && <Loading what="connectivity data" />}
      {c && <Waterways c={c} />}
      {c && <Airports c={c} master={master} />}
      {c && (
        <section aria-labelledby="rail-h">
          <h2 id="rail-h">Rail loops and bus grid</h2>
          <p className="muted"><ProposedTag /> Everything on this map is a proposal. Whether the rail lines exist, are double-track or electrified was not checked: the sources give only the state's total rail length.</p>
          <div className="seg" role="radiogroup" aria-label="Network">
            <button role="radio" aria-checked={layer === 'rail'} className={layer === 'rail' ? 'chip on' : 'chip'} onClick={() => setLayer('rail')}>Rail loops</button>
            <button role="radio" aria-checked={layer === 'bus'} className={layer === 'bus' ? 'chip on' : 'chip'} onClick={() => setLayer('bus')}>Bus grid between hubs</button>
          </div>
          <div className="net-layout">
            <div className="net-map">
              <DistrictMap geo={mg} label="Schematic map of proposed rail loops and bus trunk lines" fill={() => '#f3f5f6'}
                overlay={<Overlays geo={mg} data={c} layers={{ rail: layer === 'rail', ebus: layer === 'bus', hqs: true }} />} />
              <p className="muted small">Lines join district headquarters in straight segments. They show which places are linked, not where track would run.</p>
            </div>
            <div className="net-list">
              {layer === 'rail' ? (
                <table className="tbl tbl-small proposed-tbl">
                  <caption className="sr-only">Proposed rail loops</caption>
                  <thead><tr><th>Line</th><th>Stops (district headquarters)</th><th className="num">Length</th></tr></thead>
                  <tbody>
                    {c.public_transport.regional_rail_loops.loops.map((l: any) => (
                      <tr key={l.id}>
                        <th scope="row">{l.name}<span className="muted small block">{l.topology}</span></th>
                        <td>{l.district_hq_stops.join(', ')}</td>
                        <td className="num nowrap">{fmtNum(l.length_km, 0)} km</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <>
                  <p>Each district headquarters connects to its division hub by feeder bus. The hubs are linked by express trunk lines.</p>
                  <ul className="plain">
                    {Object.entries<string[]>(c.public_transport.intercity_ebus_grid.design.trunk_lines).map(([k, v]) => (
                      <li key={k}><strong>{k.split(' (')[0]}</strong>: {v.join(', ')}</li>
                    ))}
                  </ul>
                </>
              )}
              <p className="muted small">Rail: {c.public_transport.regional_rail_loops.districts_without_rail_loop_stop?.length ? `${c.public_transport.regional_rail_loops.districts_without_rail_loop_stop.join(', ')} has no rail stop in the proposal, so it relies on the bus grid. ` : ''}Standard proposed: {c.public_transport.regional_rail_loops.standard}.</p>
            </div>
          </div>
        </section>
      )}
      {c && (
        <section aria-labelledby="cg-h">
          <h2 id="cg-h">What was not obtained</h2>
          <p className="muted">The full list is on the <a href={href('data-gaps')}>data gaps</a> page.</p>
          <ul className="plain gap-list">
            {[...c.aviation.gaps, ...c.waterways.baseline_verified.gaps].map((g: any, i: number) => (
              <li key={i}>{typeof g === 'string' ? g : g.metric}</li>
            ))}
          </ul>
        </section>
      )}
    </Page>
  );
}

function Waterways({ c }: { c: any }) {
  const wb = c.waterways.baseline_verified;
  const lad = wb.nw1_lad_bihar_stretches;
  const terms = wb.nw1_terminals_bihar;
  const cargo = wb.nw1_cargo_whole_nw1_not_bihar_only;
  const arch = c.waterways.nw1_architecture;
  const nw37 = c.waterways.nw37_gandak_seasonal_plan;
  const jet = wb.nw37_gandak_jetties;
  return (
    <section aria-labelledby="ww-h">
      <h2 id="ww-h">Waterways: the Ganga (NW-1) and the Gandak (NW-37)</h2>
      <p>NW-1 is the national waterway on the Ganga. NW-37 is the Gandak river. Depth is the guaranteed depth of the channel in metres, which decides how heavy a barge can sail.</p>

      <div className="two-col">
        <div>
          <h3>Confirmed today <StatusTag status="official" /></h3>
          <table className="tbl tbl-small">
            <caption className="sr-only">Guaranteed depth by stretch of NW-1 in Bihar</caption>
            <thead><tr><th>Stretch of the Ganga</th><th className="num">Depth ({lad.year.split(' ')[0]})</th></tr></thead>
            <tbody>{lad.value.map((r: any) => (<tr key={r.stretch}><th scope="row">{r.stretch}</th><td className="num">{fmtNum(r.lad_m, 1)} m</td></tr>))}</tbody>
          </table>
          <p className="muted small">Depth is the target the authority maintains, not a measured depth. <Cite e={lad} /></p>
          <table className="tbl tbl-small">
            <caption className="sr-only">Terminals on NW-1 in Bihar</caption>
            <thead><tr><th>Terminal</th><th>Type</th><th className="num">Capacity (containers a year)</th></tr></thead>
            <tbody>{terms.value.map((t: any) => (
              <tr key={t.terminal}><th scope="row">{t.terminal}</th><td>{t.note ?? (t.inaugurated ? `opened ${t.inaugurated.slice(0, 4)}` : '')}</td><td className="num">{t.capacity_teu_per_annum ? fmtNum(t.capacity_teu_per_annum, 0) : <span className="na">Not available</span>}</td></tr>
            ))}</tbody>
          </table>
          <p className="muted small">{terms.year}. <Cite e={terms} /></p>
          <ul className="plain">
            <li>Cargo carried on all of NW-1, {cargo.year}: <strong>{formatValue(Number(cargo.value), 'million_tonnes', ' million tonnes')}</strong>. This is the whole waterway from Prayagraj to Haldia, not Bihar alone. <Cite e={cargo} /></li>
            <li>NW-37 in Bihar: <strong>2 jetties</strong>, {nw37.verified.nw37_bihar_km} km of the river inside Bihar. Their locations are not stated. <Cite e={jet} /></li>
          </ul>
        </div>
        <div>
          <Proposal title="Proposed upgrade of NW-1 from Buxar to Haldia">
            <table className="tbl tbl-small">
              <caption className="sr-only">Proposed depths by stretch</caption>
              <thead><tr><th>Stretch</th><th className="num">Confirmed depth</th><th className="num">Proposed depth</th></tr></thead>
              <tbody>{arch.stretches.map((s: any) => (
                <tr key={s.id}>
                  <th scope="row">{s.name.replace(/\s*->\s*/g, ' to ')}</th>
                  <td className="num">{s.lad_verified_target_m ? `${fmtNum(s.lad_verified_target_m, 1)} m` : <span className="na">Not available</span>}</td>
                  <td className="num proposed-cell">{fmtNum(s.lad_proposal.phase2_m, 1)} m</td>
                </tr>
              ))}</tbody>
            </table>
            <p className="small">The proposal is a depth of {fmtNum(arch.stretches[0].lad_proposal.phase2_m, 1)} m all the way, so that a barge carrying about {fmtNum(arch.barge_design.dwt_at_3_0m_lad_t, 0)} tonnes can sail (about {fmtNum(arch.barge_design.dwt_at_2_5m_lad_t, 0)} tonnes at 2.5 m). Barge size is an engineering estimate by the commission.</p>
            <h4>Proposed new terminals and jetties</h4>
            <ul className="plain">
              {Array.from(new Set(arch.stretches.flatMap((s: any) => s.terminals_proposed))).map((t: any) => <li key={t}>{String(t).replace(/\s*->\s*/g, ' to ')}</li>)}
            </ul>
            <p className="muted small">NW-37 plan: a river-barge service on the lower Gandak from {nw37.design.active_reach}, only in the monsoon months, using small barges of {nw37.design.vessel}. No river flow data was obtained, so this is a rough proposal.</p>
          </Proposal>
        </div>
      </div>
    </section>
  );
}

function Airports({ c, master }: { c: any; master: any }) {
  const mp: any[] = c.aviation.masterplan;
  const traffic = stateEntry(master, 'geo_infra', 'bihar_air_traffic_fy2025_26') as Entry | undefined;
  const hasTraffic = (d: string) => dEntry(master, d, 'airport_passengers_fy2025_26');
  const rows = mp.map((a) => {
    const k = airportKind(a.status);
    const pax = k !== 'proposed' && k !== 'building' ? hasTraffic(a.host_district) : undefined;
    const hasPaxEntry = pax && pax.status === 'VERIFIED' && ['Patna', 'Darbhanga', 'Gaya', 'Purnea'].some((n) => a.airport.startsWith(n));
    return { a, k, pax: hasPaxEntry ? pax : undefined, freight: hasPaxEntry ? dEntry(master, a.host_district, 'air_freight_mt_fy2025_26') : undefined };
  });
  const order = { existing: 0, building: 1, proposed: 2 } as const;
  rows.sort((x, y) => order[x.k] - order[y.k]);
  const bihta = c.aviation.baseline_verified.only_official_capacity_figure;
  return (
    <section aria-labelledby="av-h">
      <h2 id="av-h">Airports</h2>
      <div className="notice" role="note">
        <StatusTag status="gap" />
        <p><strong>{ICAO_NOTE_HEAD}.</strong> The sources collected do not print the runway length, ICAO aerodrome code or terminal capacity of the four working airports. The only official capacity figure is for Bihta, designed for 5 million passengers a year. Every runway, code and capacity in the right-hand columns is a design figure proposed by the commission.</p>
      </div>
      <div className="tbl-wrap">
        <table className="tbl tbl-air" data-testid="airports-table">
          <thead>
            <tr>
              <th rowSpan={2}>Airport</th>
              <th rowSpan={2}>Status</th>
              <th colSpan={2} className="grp-official">Official data, FY 2025-26</th>
              <th colSpan={4} className="grp-proposed">Proposed by this commission</th>
            </tr>
            <tr>
              <th className="num">Passengers</th>
              <th className="num">Freight</th>
              <th>ICAO code</th>
              <th className="num">Runway</th>
              <th className="num">Capacity, first phase</th>
              <th className="num">Capacity, by 2047</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ a, k, pax, freight }) => (
              <tr key={a.airport} className={'air-' + k}>
                <th scope="row">{shortAirport(a.airport)}<span className="muted small block">{a.host_district} district</span></th>
                <td>{k === 'existing' ? 'Working' : k === 'building' ? 'Being built' : a.status.startsWith('proposed-by-govt') ? 'Announced by government' : 'Proposed'}</td>
                <td className="num">{pax ? formatEntry(pax as Entry, '') : <span className="na">{k === 'proposed' ? 'None yet' : 'Not available'}</span>}</td>
                <td className="num">{freight ? formatValue((freight as Entry).value, 'tonnes') : <span className="na">{k === 'proposed' ? 'None yet' : 'Not available'}</span>}</td>
                <td className="proposed-cell">{a.icao_aerodrome_reference_code.value}{a.icao_location_indicator?.value ? <span className="muted small"> ({a.icao_location_indicator.value})</span> : null}</td>
                <td className="num proposed-cell">{fmtNum(a.runway_m.value, 0)} m</td>
                <td className="num proposed-cell">{fmtNum(a.phase1_mppa.value, 1)} million</td>
                <td className="num proposed-cell">{fmtNum(a.phase2_mppa.value, 1)} million</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        Passengers: arrivals plus departures, April 2025 to March 2026. Freight in tonnes. All four working airports together: {traffic ? `${fmtNum(traffic.value.passengers.total, 0)} passengers and ${fmtNum(traffic.value.freight_mt.total, 1)} tonnes` : ''}. <Cite e={traffic} />.
        The runway shown is the length the design needs for that aircraft class, not the runway that exists today. Capacity is in millions of passengers a year. {typeof bihta === 'string' ? '' : ''}
      </p>
      <p className="muted small">Airports announced by the government, and those being built, are taken from the Ministry of Civil Aviation annual report. The proposed new airports in Nalanda, Rohtas, East Champaran and Bhagalpur are the commission's own suggestion.</p>
      <div className="map-inline">
        <h3>Where the airports are</h3>
        <AirportMap c={c} />
      </div>
    </section>
  );
}

function AirportMap({ c }: { c: any }) {
  const { geo } = useCore();
  const mg = useMemo(() => buildMapGeo(geo), [geo]);
  return (
    <div className="net-layout">
      <div className="net-map">
        <DistrictMap geo={mg} label="Schematic map of airports and the NW-1 and NW-37 rivers" fill={() => '#f3f5f6'}
          overlay={<Overlays geo={mg} data={c} layers={{ airports: true, rivers: true, terminals: true }} />} />
      </div>
      <ul className="key-list">
        <li><svg width="18" height="18" aria-hidden="true"><circle cx="9" cy="9" r="6" className="ov-air ov-air-existing" /></svg> Working airport</li>
        <li><svg width="18" height="18" aria-hidden="true"><circle cx="9" cy="9" r="6" className="ov-air ov-air-building" /></svg> Being built</li>
        <li><svg width="18" height="18" aria-hidden="true"><circle cx="9" cy="9" r="5" className="ov-air ov-air-proposed" /></svg> Proposed or announced, not built</li>
        <li><svg width="18" height="18" aria-hidden="true"><path d="M1 9 H17" className="ov-river" /></svg> NW-1 and NW-37 river course (schematic)</li>
        <li><svg width="18" height="18" aria-hidden="true"><rect x="5" y="5" width="8" height="8" className="ov-term" /></svg> Terminal that exists</li>
        <li><svg width="18" height="18" aria-hidden="true"><rect x="5" y="5" width="8" height="8" className="ov-term ov-prop" /></svg> Terminal proposed</li>
      </ul>
    </div>
  );
}
