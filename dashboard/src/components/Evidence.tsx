import type { Evidence } from '../data/plans';
import { Cite } from './Status';
import { formatValue, humanize, yearText } from '../data/format';
import { metricLabel, METRIC_BY_KEY } from '../data/metrics';

function describe(e: Evidence): { who: string; what: string } {
  const parts = (e.key || '').split('.');
  if (parts[0] === 'districts') return { who: e.district || parts[1], what: metricLabel(parts[2]) };
  if (parts[0] === 'state') return { who: 'Bihar', what: metricLabel(parts[parts.length - 1]) };
  if (parts[0] === 'projects_and_schemes') return { who: 'Bihar', what: humanize(parts[1]) };
  return { who: e.district || '', what: humanize(parts[parts.length - 1] || 'Figure') };
}

export function EvidenceTable({ items }: { items: Evidence[] }) {
  if (!items?.length) return null;
  return (
    <div className="tbl-wrap">
      <table className="tbl tbl-small">
        <thead><tr><th>Where</th><th>Figure</th><th className="num">Value</th><th>Year</th><th>Source</th></tr></thead>
        <tbody>
          {items.map((e, i) => {
            const d = describe(e);
            const key = (e.key || '').split('.').pop() || '';
            const text = typeof e.value === 'string';
            return (
              <tr key={i}>
                <td>{d.who}</td>
                <td>{d.what}</td>
                <td className="num">{text ? <span className="quote">{e.value}</span> : formatValue(e.value, e.unit, METRIC_BY_KEY[key]?.unitText)}</td>
                <td>{e.year ? yearText(e as any) : ''}</td>
                <td><Cite e={e as any} /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function EvidenceFold({ items, label = 'Figures behind this' }: { items: Evidence[]; label?: string }) {
  if (!items?.length) return null;
  return (
    <details className="fold">
      <summary>{label} ({items.length})</summary>
      <EvidenceTable items={items} />
    </details>
  );
}
