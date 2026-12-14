import { useEffect, useState } from 'react';
import { CoreContext, loadJson, type Core } from './data/load';
import { useRoute, href } from './router';
import { ErrorBox, Loading } from './components/ui';
import { Overview } from './pages/Overview';
import { MapPage } from './pages/MapPage';
import { Divisions, DivisionPage } from './pages/Divisions';
import { Districts, DistrictPage } from './pages/Districts';
import { Connectivity } from './pages/Connectivity';
import { Methodology } from './pages/Methodology';
import { DataGaps } from './pages/DataGaps';
import { Sources } from './pages/Sources';

const NAV: { to: string; label: string }[] = [
  { to: '', label: 'Overview' },
  { to: 'map', label: 'Map' },
  { to: 'divisions', label: 'Divisions' },
  { to: 'districts', label: 'Districts' },
  { to: 'connectivity', label: 'Connectivity' },
  { to: 'methodology', label: 'Methodology' },
  { to: 'data-gaps', label: 'Data gaps' },
  { to: 'sources', label: 'Sources' },
];

export function App() {
  const route = useRoute();
  const [core, setCore] = useState<Core | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([loadJson('verified_master_bihar.json'), loadJson('bihar_38_districts.geojson')]).then(
      ([master, geo]) => setCore({ master, geo }),
      (e) => setError(String(e.message || e)),
    );
  }, []);

  const section = route.path[0] || '';
  let page = null;
  if (core) {
    switch (section) {
      case '': page = <Overview />; break;
      case 'map': page = <MapPage />; break;
      case 'divisions': page = route.path[1] ? <DivisionPage name={route.path[1]} /> : <Divisions />; break;
      case 'districts': page = route.path[1] ? <DistrictPage name={route.path[1]} /> : <Districts />; break;
      case 'connectivity': page = <Connectivity />; break;
      case 'methodology': page = <Methodology />; break;
      case 'data-gaps': page = <DataGaps />; break;
      case 'sources': page = <Sources />; break;
      default: page = (
        <main className="page" id="main"><h1>Page not found</h1><p>Use the menu above, or go to the <a href={href('')}>overview</a>.</p></main>
      );
    }
  }

  return (
    <>
      <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById('main')?.focus(); }}>Skip to content</a>
      <header className="site-header">
        <div className="header-in">
          <a className="brand" href={href('')}>Bihar regional plan</a>
          <nav aria-label="Main">
            <ul className="nav">
              {NAV.map((n) => (
                <li key={n.to}>
                  <a href={href(n.to)} className={section === n.to ? 'active' : ''} aria-current={section === n.to ? 'page' : undefined}>{n.label}</a>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </header>
      {error && <main className="page"><ErrorBox error={error} /></main>}
      {!core && !error && <main className="page"><Loading what="district data" /></main>}
      {core && <CoreContext.Provider value={core}>{page}</CoreContext.Provider>}
      <footer className="site-footer">
        <div className="footer-in">
          <p>Every figure on this site is read from official publications. Proposals are marked and kept apart from facts.</p>
          <p><a href={href('methodology')}>How this was made</a> <a href={href('sources')}>All sources</a> <a href={href('data-gaps')}>What is missing</a></p>
        </div>
      </footer>
    </>
  );
}
