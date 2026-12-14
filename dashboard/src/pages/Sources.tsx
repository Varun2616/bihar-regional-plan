import { useEffect, useMemo, useState } from 'react';
import { loadSources, type SourceDoc } from '../data/sources';
import { useJson } from '../data/load';
import { Loading, Page } from '../components/ui';

export function Sources() {
  const [docs, setDocs] = useState<SourceDoc[] | null>(null);
  const { data: fetchLog } = useJson<{ fetches: { key: string; status: string; url: string }[] }>('sources_index.json');
  const [q, setQ] = useState('');
  useEffect(() => { loadSources().then(setDocs); }, []);

  const groups = useMemo(() => {
    if (!docs) return [];
    const needle = q.trim().toLowerCase();
    const by = new Map<string, SourceDoc[]>();
    for (const d of docs) {
      if (needle && !(d.title + d.org + d.url).toLowerCase().includes(needle)) continue;
      (by.get(d.org) ?? by.set(d.org, []).get(d.org)!).push(d);
    }
    return [...by.entries()].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0]));
  }, [docs, q]);

  const failed = (fetchLog?.fetches ?? []).filter((f) => f.status.toUpperCase().startsWith('FAILED'));

  return (
    <Page title="Sources" intro={<p>Every web address that a figure on this site points to, grouped by publisher. Links open the original document.</p>}>
      {!docs ? <Loading what="sources" /> : (
        <>
          <div className="table-tools">
            <label htmlFor="ssearch">Search sources</label>
            <input id="ssearch" name="source-search" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Publisher or document" autoComplete="off" />
            <span className="muted" role="status">{groups.reduce((n, g) => n + g[1].length, 0)} documents from {groups.length} publishers</span>
          </div>
          {groups.map(([org, list]) => (
            <section key={org} className="src-group" aria-label={org}>
              <h2>{org} <span className="muted count">{list.length}</span></h2>
              {list.length > 8 && !q ? (
                <details>
                  <summary>Show all {list.length} documents</summary>
                  <DocList list={list} />
                </details>
              ) : <DocList list={list} />}
            </section>
          ))}
          {failed.length > 0 && !q && (
            <section>
              <h2>Documents that could not be obtained</h2>
              <p className="muted">These were tried and failed, so no figure on this site relies on them.</p>
              <ul className="src-list">{failed.map((f) => <li key={f.key}><span className="url">{f.url}</span></li>)}</ul>
            </section>
          )}
        </>
      )}
    </Page>
  );
}

function DocList({ list }: { list: SourceDoc[] }) {
  return (
    <ul className="src-list">
      {[...list].sort((a, b) => a.title.localeCompare(b.title) || a.url.localeCompare(b.url)).map((d) => (
        <li key={d.url}>
          <a href={d.url} target="_blank" rel="noopener noreferrer">{d.title}</a>
          <span className="muted small"> {d.uses} {d.uses === 1 ? 'figure' : 'figures'} cite this{d.pages.size ? `, pages ${[...d.pages].sort((a, b) => a - b).slice(0, 6).join(', ')}${d.pages.size > 6 ? ' and more' : ''}` : ''}</span>
          <span className="url">{d.url}</span>
        </li>
      ))}
    </ul>
  );
}
