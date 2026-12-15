import { createContext, useContext, useEffect, useState } from 'react';
import type { Geo, Master } from './types';

const cache = new Map<string, Promise<any>>();

export function loadJson<T = any>(file: string): Promise<T> {
  let p = cache.get(file);
  if (!p) {
    p = fetch(import.meta.env.BASE_URL + 'data/' + file).then((r) => {
      if (!r.ok) throw new Error(`Could not load ${file} (HTTP ${r.status})`);
      return r.json();
    });
    p.catch(() => cache.delete(file));
    cache.set(file, p);
  }
  return p;
}

export interface Loaded<T> { data?: T; error?: string; }

export function useJson<T = any>(file: string): Loaded<T> {
  const [state, setState] = useState<Loaded<T>>({});
  useEffect(() => {
    if (!file) return; // empty name = nothing requested (e.g. map overlays switched off)
    let live = true;
    loadJson<T>(file).then(
      (data) => live && setState({ data }),
      (e) => live && setState({ error: String(e.message || e) }),
    );
    return () => { live = false; };
  }, [file]);
  return state;
}

export interface Core { master: Master; geo: Geo; }
export const CoreContext = createContext<Core | null>(null);
export const useCore = (): Core => {
  const c = useContext(CoreContext);
  if (!c) throw new Error('Core data not loaded');
  return c;
};
