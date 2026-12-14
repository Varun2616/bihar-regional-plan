import { useMemo } from 'react';
import { useCore } from '../data/load';
import { usePlans } from '../data/plans';
import { Page, Loading, numWord } from '../components/ui';
import { ColumnChart } from '../components/Charts';
import { Cite, ProposedTag, StatusTag } from '../components/Status';
import { columnValues, dEntry, stateEntry } from '../data/derive';
import { fmtNum, formatEntry, formatValue } from '../data/format';
import { href } from '../router';
import type { Entry } from '../data/types';

interface FactProps {
  value: string; label: string; context: React.ReactNode; year: string; cites: React.ReactNode; tag?: React.ReactNode; bars?: { name: string; pct: number }[];
}
function Fact({ value, label, context, year, cites, tag, bars }: FactProps) {
  return (
    <article className="fact">
      <p className="fact-label">{label}</p>
      <p className="fact-value">{value}</p>
      {bars && (
        <div className="fact-bars" aria-hidden="true">
          {bars.map((b) => (
            <div key={b.name} className="fb-row"><span>{b.name}</span><span className="fb-track"><span className="fb-bar" style={{ width: `${b.pct}%` }} /></span></div>
          ))}
        </div>
      )}
      <p className="fact-context">{context}</p>
      <p className="fact-src">{year} {cites} {tag}</p>
    </article>
  );
}

export function Overview() {
  const { master } = useCore();
  const { data: plans } = usePlans();
  const nDiv = Object.keys(master.divisions).length;
  const nDist = Object.keys(master.districts).length;

  const percap = useMemo(() => columnValues(master, 'per_capita_gddp_current').sort((a, b) => b.value - a.value), [master]);
  const mpi = useMemo(() => columnValues(master, 'mpi_headcount').sort((a, b) => b.value - a.value), [master]);
  const lowest = percap[percap.length - 1];
  const second = percap[1];
  const percapEntry = dEntry(master, 'Patna', 'per_capita_gddp_current');
  const targetYear = useMemo(() => {
    if (!plans) return null;
    const ys = Object.values(plans.plans).flatMap((p) => p.milestones.map((m) => Number(m.year)));
    return ys.length ? Math.max(...ys) : null;
  }, [plans]);

  const base = plans?.southSummary?.centralisation_baseline;
  const gShare = base?.patna_district_gddp_share_of_38_district_sum_pct;
  const pShare = base?.patna_district_population_share_of_38_district_sum_pct;
  const air = base?.patna_air_share_of_bihar_aai_traffic_fy2025_26;
  const ger = stateEntry(master, 'human_capital_labour', 'udise_ger_secondary_9_10_total');
  const yu = stateEntry(master, 'human_capital_labour', 'UR_youth_15_29_urban');
  const yuF = stateEntry(master, 'human_capital_labour', 'UR_youth_15_29_urban_female');
  const mpiState = stateEntry(master, 'health_disasters', 'mpi_headcount_state');
  const mpiEntry = (d: string) => dEntry(master, d, 'mpi_headcount') as Entry;

  const chartItems = percap.map((p) => ({ name: p.district, value: p.value, tone: p.district === 'Patna' ? ('accent' as const) : ('base' as const) }));

  return (
    <Page title={`Bihar's economy is concentrated in Patna. This plan spreads it across ${numWord(nDiv)} regional hubs.`}>
      <div className="lead">
        <p>
          Bihar has {nDist} districts in {nDiv} divisions. Patna district produces far more per person than any other, and most of the
          state's flights and freight pass through its airport. A commission has proposed one regional hub in each division, so that
          jobs, services and investment are spread across the state the way they are in Germany, where many mid-sized cities share
          economic weight.
        </p>
        <p>
          Everything shown as fact comes from official publications such as the Census, NITI Aayog, the Reserve Bank of India and the
          Bihar government. What the commission proposes{targetYear ? ` for the years up to ${targetYear}` : ''} is shown separately and
          always labelled. Where an official figure does not exist, the site says so rather than filling the gap.
        </p>
      </div>

      <section aria-labelledby="facts-h">
        <h2 id="facts-h">What the data says</h2>
        {!plans ? <Loading what="headline figures" /> : (
          <div className="facts">
            {gShare && pShare && (
              <Fact
                value={`${fmtNum(gShare.value)}%`}
                label="Patna district's share of the output of all 38 districts"
                bars={[{ name: 'Share of output', pct: gShare.value }, { name: 'Share of people', pct: pShare.value }]}
                context={<>It holds {fmtNum(pShare.value)}% of the people. Its share of output is {fmtNum(base.primacy_ratio_gddp_share_over_population_share.value)} times its share of population.</>}
                year={`${gShare.numerator.year} output, ${pShare.numerator.year} population.`}
                cites={<><Cite e={gShare.numerator} /> <Cite e={pShare.numerator} /></>}
                tag={<span className="tag tag-derived">Calculated from official figures</span>}
              />
            )}
            {percapEntry && lowest && (
              <Fact
                value={formatEntry(percapEntry)}
                label="Output per person in Patna district"
                context={<>{lowest.district}, the lowest district, produces {formatValue(lowest.value, 'INR')} per person. Patna is {fmtNum(percap[0].value / lowest.value, 1)} times higher. The next highest district, {second.district}, is {formatValue(second.value, 'INR')}.</>}
                year={`${percapEntry.year}, current prices.`}
                cites={<Cite e={percapEntry} />}
                tag={<StatusTag entry={percapEntry} />}
              />
            )}
            {mpi.length > 0 && (
              <Fact
                value={`${fmtNum(mpi[mpi.length - 1].value)}% to ${fmtNum(mpi[0].value)}%`}
                label="People in multidimensional poverty, lowest to highest district"
                context={<>{mpi[mpi.length - 1].district} has the lowest rate and {mpi[0].district} the highest.{mpiState ? ` The Bihar-wide rate is ${fmtNum(mpiState.value)}% (${mpiState.year}).` : ''}</>}
                year={`${mpiEntry(mpi[0].district).year}.`}
                cites={<Cite e={mpiEntry(mpi[0].district)} />}
                tag={<StatusTag entry={mpiEntry(mpi[0].district)} />}
              />
            )}
            {yu && (
              <Fact
                value={`${fmtNum(yu.value)}%`}
                label="Unemployment among urban young people, age 15 to 29, Bihar"
                context={<>{yuF ? `For young urban women it is ${fmtNum(yuF.value)}%. ` : ''}No official figure exists for districts, so the map cannot show it.</>}
                year={`${yu.year}.`}
                cites={<Cite e={yu} />}
                tag={<StatusTag entry={yu} />}
              />
            )}
            {ger && (
              <Fact
                value={`${fmtNum(ger.value)}%`}
                label="Enrolment in secondary school (classes 9 and 10), Bihar"
                context={<>{ger.india_value != null ? `For India as a whole the figure is ${fmtNum(ger.india_value)}%. ` : ''}This is total enrolment as a share of the children of the right age.</>}
                year={`${ger.year}.`}
                cites={<Cite e={ger} />}
                tag={<StatusTag entry={ger} />}
              />
            )}
            {air && (
              <Fact
                value={`${fmtNum(air.passengers_pct)}%`}
                label="Share of Bihar's air passengers using Patna airport"
                context={<>Patna also handles {fmtNum(air.freight_pct)}% of air freight. Gaya, Darbhanga and Purnea together serve the rest.</>}
                year={`${air.evidence?.[0]?.year}.`}
                cites={<Cite e={air.evidence?.[0]} />}
                tag={<span className="tag tag-derived">Calculated from official figures</span>}
              />
            )}
          </div>
        )}
      </section>

      <section aria-labelledby="chart-h" className="chart-section">
        <h2 id="chart-h">Output per person, district by district</h2>
        <p className="muted">Gross district domestic product per person, {percapEntry?.year}, current prices. Each bar is one district.</p>
        <ColumnChart items={chartItems} format={(n) => formatValue(n, 'INR')} label="Output per person for each of the 38 districts, highest to lowest" direct={['Patna', second.district, lowest.district]} />
        <p className="chart-foot">Source: <Cite e={percapEntry} />. <a href={href('districts')}>See every district in a table</a>.</p>
      </section>

      <section aria-labelledby="hubs-h">
        <h2 id="hubs-h">The proposed hubs</h2>
        <p className="muted">One hub city in each division. <ProposedTag /></p>
        {!plans ? <Loading what="plan" /> : (
          <ul className="hub-grid">
            {Object.keys(master.divisions).map((d) => {
              const p = plans.plans[d];
              return (
                <li key={d}>
                  <a href={href('divisions/' + d)} className="hub">
                    <span className="hub-div">{d} division</span>
                    <span className="hub-city">{p?.anchor ?? ''}</span>
                    <span className="hub-n">{master.divisions[d].n} districts</span>
                  </a>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section aria-labelledby="read-h">
        <h2 id="read-h">How to read this site</h2>
        <div className="read-grid">
          <div className="read-item">
            <StatusTag status="official" />
            <p>A figure published by an official source for that district, with its year and a link to the document.</p>
          </div>
          <div className="read-item">
            <StatusTag status="state" />
            <p>The source publishes this for Bihar as a whole, not for districts. Districts are shown grey with a note. Nothing is split between districts.</p>
          </div>
          <div className="read-item">
            <StatusTag status="gap" />
            <p>No official figure was found. It appears grey, never as zero and never estimated.</p>
          </div>
          <div className="read-item read-proposal">
            <ProposedTag />
            <p>Anything the commission suggests. These are plans and targets, not facts and not forecasts. They sit in dashed boxes.</p>
          </div>
        </div>
        <p className="muted">
          New here? Start with the <a href={href('map')}>map</a>, then open a <a href={href('divisions')}>division</a>. The{' '}
          <a href={href('methodology')}>methodology</a> explains how the figures were checked.
        </p>
      </section>
    </Page>
  );
}
