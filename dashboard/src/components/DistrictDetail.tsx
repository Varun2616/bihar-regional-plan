import { useMemo } from 'react';
import { useCore } from '../data/load';
import { METRIC_BY_KEY, THEMES, metricLabel, type Theme } from '../data/metrics';
import { dEntry, rankOf, statusOf } from '../data/derive';
import { formatEntry, yearText } from '../data/format';
import { Cite, StatusTag } from './Status';
import { href } from '../router';

const ordinal = (n: number) => n;

export function DistrictFigures({ district, compact }: { district: string; compact?: boolean }) {
  const { master } = useCore();
  const groups = useMemo(() => {
    const row = master.districts[district] || {};
    const by: Record<string, string[]> = {};
    for (const key of Object.keys(row)) {
      const e = row[key];
      if (!e || typeof e !== 'object') continue;
      const th: string = METRIC_BY_KEY[key]?.theme ?? 'Other figures';
      (by[th] ||= []).push(key);
    }
    const order = [...THEMES as readonly string[], 'Other figures'];
    return order.filter((t) => by[t]).map((t) => ({
      theme: t,
      keys: by[t].sort((a, b) => {
        const ga = statusOf(row[a]) === 'gap' ? 1 : 0;
        const gb = statusOf(row[b]) === 'gap' ? 1 : 0;
        return ga - gb;
      }),
    }));
  }, [master, district]);

  return (
    <div className={'figures' + (compact ? ' figures-compact' : '')}>
      {groups.map((g) => (
        <section key={g.theme} className="fig-group">
          <h3>{g.theme}</h3>
          <div className="fig-rows">
            {g.keys.map((key) => {
              const e = dEntry(master, district, key)!;
              const st = statusOf(e);
              const rk = st === 'official' && typeof e.value === 'number' ? rankOf(master, key, district) : null;
              const unitText = METRIC_BY_KEY[key]?.unitText;
              return (
                <div className={'fig-row fig-' + st} key={key} data-metric={key}>
                  <div className="fig-label">{metricLabel(key)}</div>
                  <div className="fig-value">
                    {st === 'gap' ? <span className="na">Not available</span> : <span className="num">{formatEntry(e, unitText)}</span>}
                    {rk && rk.of >= 30 && <span className="rank" title="Rank among districts with data, 1 = highest value">{ordinal(rk.rank)} of {rk.of}</span>}
                  </div>
                  <div className="fig-meta">
                    {st === 'gap' ? (
                      <span className="why">{e.reason ? shorten(e.reason, compact ? 90 : 160) : 'No official district figure'}</span>
                    ) : (
                      <>
                        <span className="yr">{yearText(e)}</span>
                        <Cite e={e} />
                      </>
                    )}
                    <StatusTag entry={e} />
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      ))}
    </div>
  );
}

function shorten(s: string, n: number) {
  return s.length > n ? s.slice(0, n - 1).replace(/\s+\S*$/, '') + '…' : s;
}

export function DistrictHeader({ district, level = 2 }: { district: string; level?: 1 | 2 }) {
  const { master } = useCore();
  const div = master.districts[district]?.division;
  const H = level === 1 ? 'h1' : 'h2';
  return (
    <div className="district-head">
      <H>{district}</H>
      {div && <p className="muted">Part of <a href={href('divisions/' + div)}>{div} division</a></p>}
    </div>
  );
}
