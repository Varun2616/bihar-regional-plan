import { loadJson } from './load';

export interface SourceDoc { url: string; org: string; title: string; uses: number; pages: Set<number> }

const FILES = ['verified_master_bihar.json', 'strategy_north_bihar.json', 'strategy_south_central_bihar.json', 'connectivity_aviation_waterways.json'];

function walk(o: any, out: Map<string, SourceDoc>) {
  if (Array.isArray(o)) { for (const x of o) walk(x, out); return; }
  if (!o || typeof o !== 'object') return;
  if (typeof o.url === 'string' && /^https?:\/\//.test(o.url)) {
    const key = o.url;
    const cur = out.get(key) ?? { url: key, org: '', title: '', uses: 0, pages: new Set<number>() };
    cur.uses++;
    if (!cur.org && typeof o.source_org === 'string') cur.org = o.source_org;
    if (!cur.title && typeof o.document === 'string') cur.title = o.document;
    if (typeof o.page === 'number') cur.pages.add(o.page);
    out.set(key, cur);
  }
  for (const v of Object.values(o)) walk(v, out);
}

let cached: Promise<SourceDoc[]> | null = null;
export function loadSources(): Promise<SourceDoc[]> {
  if (!cached) {
    cached = Promise.all(FILES.map((f) => loadJson(f))).then((all) => {
      const m = new Map<string, SourceDoc>();
      for (const j of all) walk(j, m);
      const list = [...m.values()];
      for (const s of list) {
        if (!s.org) s.org = new URL(s.url).hostname;
        if (!s.title) s.title = new URL(s.url).pathname.split('/').filter(Boolean).pop() || s.url;
      }
      return list;
    });
  }
  return cached;
}
