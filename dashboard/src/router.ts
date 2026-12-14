import { useEffect, useState } from 'react';

export interface Route { path: string[]; query: URLSearchParams; }

export function parseHash(): Route {
  const raw = window.location.hash.replace(/^#\/?/, '');
  const [p, q] = raw.split('?');
  const path = p.split('/').filter(Boolean).map(decodeURIComponent);
  return { path, query: new URLSearchParams(q || '') };
}

export function useRoute(): Route {
  const [route, setRoute] = useState<Route>(parseHash());
  useEffect(() => {
    const on = () => setRoute(parseHash());
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, []);
  return route;
}

export function href(path: string, query?: Record<string, string | undefined>): string {
  const q = new URLSearchParams();
  if (query) for (const [k, v] of Object.entries(query)) if (v) q.set(k, v);
  const qs = q.toString();
  return '#/' + path.replace(/^\//, '') + (qs ? '?' + qs : '');
}

/** Replace the hash without adding a history entry and without scrolling. */
export function replaceQuery(path: string, query: Record<string, string | undefined>) {
  history.replaceState(null, '', href(path, query));
  window.dispatchEvent(new HashChangeEvent('hashchange'));
}
