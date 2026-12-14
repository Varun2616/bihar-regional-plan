import { useState } from 'react';
import { useWidth } from './useWidth';

export interface BarItem { name: string; value: number; tone?: 'accent' | 'base' | 'muted'; note?: string }

/** Sorted column chart with a few direct labels and a hover readout. */
export function ColumnChart({ items, format, label, direct, height = 260 }: {
  items: BarItem[]; format: (n: number) => string; label: string; direct: string[]; height?: number;
}) {
  const [ref, w] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const H = height, top = 28, bottom = 8, left = 4, right = 4;
  const max = Math.max(...items.map((i) => i.value));
  const n = items.length;
  const bw = w > 0 ? (w - left - right) / n : 10;
  const inner = H - top - bottom;
  const y = (v: number) => top + inner - (v / max) * inner;
  return (
    <div ref={ref} className="chart" data-testid="column-chart">
      {w > 0 && (
        <svg width={w} height={H} role="img" aria-label={label}>
          <line x1={0} x2={w} y1={H - bottom} y2={H - bottom} className="axis" />
          {items.map((it, i) => {
            const x = left + i * bw;
            const barW = Math.max(2, bw - 2);
            const yy = y(it.value);
            return (
              <g key={it.name} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
                <rect x={x} y={0} width={bw} height={H} fill="transparent" />
                <rect x={x} y={yy} width={barW} height={H - bottom - yy} rx={2}
                  className={'bar bar-' + (it.tone || 'base') + (hover === i ? ' bar-hover' : '')} />
              </g>
            );
          })}
          {items.map((it, i) => {
            if (!direct.includes(it.name) && hover !== i) return null;
            const x = left + i * bw + bw / 2;
            const yy = y(it.value);
            const txt = `${it.name} ${format(it.value)}`;
            const anchor = x > w - 120 ? 'end' : x < 120 ? 'start' : 'middle';
            return <text key={'l' + it.name} x={anchor === 'end' ? x + 4 : anchor === 'start' ? x - 4 : x} y={Math.max(14, yy - 6)} textAnchor={anchor} className="chart-label">{txt}</text>;
          })}
        </svg>
      )}
    </div>
  );
}

/** Horizontal bars for a short list, with values printed at the end of each bar. */
export function HBars({ items, format, label, max }: {
  items: { name: string; value: number | null; tone?: 'accent' | 'base'; na?: boolean }[];
  format: (n: number) => string; label: string; max?: number;
}) {
  const m = max ?? Math.max(...items.map((i) => i.value ?? 0), 1);
  return (
    <ul className="hbars" aria-label={label}>
      {items.map((it) => (
        <li key={it.name}>
          <span className="hb-name">{it.name}</span>
          <span className="hb-track">
            {it.value !== null && it.value !== undefined && !it.na
              ? <span className={'hb-bar hb-' + (it.tone || 'base')} style={{ width: `${Math.max(1, (it.value / m) * 100)}%` }} />
              : <span className="hb-na" />}
          </span>
          <span className="hb-val">{it.value !== null && it.value !== undefined && !it.na ? format(it.value) : 'Not available'}</span>
        </li>
      ))}
    </ul>
  );
}
