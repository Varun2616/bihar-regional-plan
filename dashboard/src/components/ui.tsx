import type { ReactNode } from 'react';
import { useEffect } from 'react';

export function Loading({ what = 'data' }: { what?: string }) {
  return <p className="loading" role="status">Loading {what}…</p>;
}

export function ErrorBox({ error }: { error: string }) {
  return (
    <div className="error-box" role="alert">
      <strong>The data could not be loaded.</strong>
      <p>{error}. Check your connection and reload the page.</p>
    </div>
  );
}

export function Page({ title, intro, children, wide, mapPage }: { title: string; intro?: ReactNode; children: ReactNode; wide?: boolean; mapPage?: boolean }) {
  useEffect(() => { document.title = `${title} - Bihar regional plan`; window.scrollTo(0, 0); }, [title]);
  return (
    <main id="main" className={'page' + (wide ? ' page-wide' : '') + (mapPage ? ' page-map' : '')} tabIndex={-1}>
      <h1>{title}</h1>
      {intro && <div className="intro">{intro}</div>}
      {children}
    </main>
  );
}

const WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'];
export const numWord = (n: number) => WORDS[n] ?? String(n);

export function Crumbs({ items }: { items: { label: string; to?: string }[] }) {
  return (
    <nav className="crumbs" aria-label="Breadcrumb">
      {items.map((it, i) => (
        <span key={i}>
          {it.to ? <a href={it.to}>{it.label}</a> : <span aria-current="page">{it.label}</span>}
          {i < items.length - 1 && <span className="sep" aria-hidden="true">/</span>}
        </span>
      ))}
    </nav>
  );
}
