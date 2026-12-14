import { useId, useRef, useState, type ReactNode } from 'react';
import type { MapGeo } from '../data/mapgeo';

export const HATCH_FILL = 'hatch';

interface Props {
  geo: MapGeo;
  fill: (district: string) => string;
  hatch?: (district: string) => boolean;
  selected?: string | null;
  highlightDivision?: string | null;
  onSelect?: (district: string) => void;
  tip?: (district: string) => ReactNode;
  divisionLabels?: boolean;
  /** drawn above the districts, in map coordinates */
  overlay?: ReactNode;
  label: string;
  compact?: boolean;
  dim?: boolean;
}

export function DistrictMap({ geo, fill, hatch, selected, highlightDivision, onSelect, tip, divisionLabels, overlay, label, compact, dim }: Props) {
  const uid = useId().replace(/:/g, '');
  const wrap = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<{ name: string; x: number; y: number } | null>(null);
  const interactive = !!onSelect;

  const move = (name: string, e: React.MouseEvent) => {
    const r = wrap.current!.getBoundingClientRect();
    setHover({ name, x: e.clientX - r.left, y: e.clientY - r.top });
  };

  const sel = selected ? geo.districts.find((d) => d.name === selected) : null;
  const hov = hover ? geo.districts.find((d) => d.name === hover.name) : null;

  return (
    <div className={'map-wrap' + (compact ? ' map-compact' : '')} ref={wrap} onMouseLeave={() => setHover(null)}>
      <svg viewBox={`0 0 ${geo.w} ${geo.h}`} role="img" aria-label={label} className="map-svg" data-testid="map-svg">
        <defs>
          <pattern id={`${uid}-hatch`} width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="6" height="6" fill="#f1f2f4" />
            <line x1="0" y1="0" x2="0" y2="6" stroke="#b9bfc7" strokeWidth="1.6" />
          </pattern>
        </defs>
        <g>
          {geo.districts.map((d) => {
            const dimmed = highlightDivision && d.division !== highlightDivision;
            const f = hatch?.(d.name) ? `url(#${uid}-hatch)` : fill(d.name);
            return (
              <path
                key={d.name}
                d={d.d}
                fill={f}
                fillOpacity={dimmed || dim ? 0.35 : 1}
                className={'district' + (interactive ? ' district-i' : '')}
                data-district={d.name}
                tabIndex={interactive ? 0 : undefined}
                role={interactive ? 'button' : undefined}
                aria-label={interactive ? d.name : undefined}
                aria-pressed={interactive ? selected === d.name : undefined}
                onClick={interactive ? () => onSelect!(d.name) : undefined}
                onKeyDown={interactive ? (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect!(d.name); } } : undefined}
                onMouseMove={tip ? (e) => move(d.name, e) : undefined}
                onFocus={tip ? () => setHover({ name: d.name, x: d.cx * (wrap.current?.clientWidth || 800) / geo.w, y: d.cy * (wrap.current?.clientWidth || 800) / geo.w }) : undefined}
                onBlur={tip ? () => setHover(null) : undefined}
              />
            );
          })}
        </g>
        {hov && hov.name !== selected && <path d={hov.d} className="district-hover" pointerEvents="none" />}
        <path d={geo.divisionBorders} className="division-border" />
        <path d={geo.outline} className="outline" />
        {highlightDivision && <path d={geo.divisionPaths[highlightDivision]} className="division-highlight" />}
        {sel && <path d={sel.d} className="district-selected" pointerEvents="none" />}
        {overlay}
        {divisionLabels && geo.divisionLabels.map((l) => (
          <text key={l.name} x={l.x} y={l.y} className="division-label" textAnchor="middle">{l.name}</text>
        ))}
      </svg>
      {tip && hover && (
        <div className="map-tip" style={{ left: Math.min(hover.x + 14, (wrap.current?.clientWidth || 600) - 230), top: hover.y + 14 }} role="status">
          {tip(hover.name)}
        </div>
      )}
    </div>
  );
}
