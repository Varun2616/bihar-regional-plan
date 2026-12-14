"""Browser QA for the Bihar dashboard. Run with:
  /home/mchades/Bihar/.venv/bin/python -I qa/qa.py
Starts `npm run preview` itself, records its PID and kills the whole process group afterwards.
Only one headless Chromium is used at a time."""
import json, os, signal, subprocess, sys, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / 'qa' / 'screenshots'
SHOTS.mkdir(parents=True, exist_ok=True)
PORT = 4173
BASE = f'http://127.0.0.1:{PORT}/'
VIEWPORTS = [(1366, 768), (1920, 1080)]

results = {'viewports': {}, 'failures': []}


def fail(vp, msg):
    results['failures'].append(f'{vp}: {msg}')
    print('FAIL', vp, msg)


def start_preview():
    env = dict(os.environ, NODE_OPTIONS='--max-old-space-size=1536')
    p = subprocess.Popen(['npm', 'run', 'preview'], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         start_new_session=True)
    print('preview PID', p.pid)
    for _ in range(60):
        try:
            urllib.request.urlopen(BASE, timeout=1)
            return p
        except Exception:
            time.sleep(0.5)
    raise RuntimeError('preview did not start')


def stop(p):
    try:
        os.killpg(os.getpgid(p.pid), signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        p.wait(timeout=10)
    except Exception:
        os.killpg(os.getpgid(p.pid), signal.SIGKILL)
    print('preview stopped, PID', p.pid)


def run():
    master = json.load(open(ROOT / 'public/data/verified_master_bihar.json'))
    divisions = list(master['divisions'].keys())
    n_dist = len(master['districts'])
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=['--disable-dev-shm-usage', '--js-flags=--max-old-space-size=512'])
        for (w, h) in VIEWPORTS:
            vp = f'{w}x{h}'
            res = {'pages': {}, 'checks': {}}
            results['viewports'][vp] = res
            ctx = browser.new_context(viewport={'width': w, 'height': h})
            page = ctx.new_page()
            errors, external = [], []
            page.on('console', lambda m: errors.append(f'console.{m.type}: {m.text}') if m.type == 'error' else None)
            page.on('pageerror', lambda e: errors.append(f'pageerror: {e}'))
            page.on('requestfailed', lambda r: errors.append(f'requestfailed: {r.url}'))
            page.on('response', lambda r: errors.append(f'http {r.status}: {r.url}') if r.status >= 400 else None)
            page.on('request', lambda r: external.append(r.url) if not r.url.startswith(BASE) and not r.url.startswith('data:') else None)

            def visit(hash_, name, wait_sel='main h1', shot=True, full=True):
                before = len(errors)
                page.goto(BASE + '#/' + hash_.lstrip('#/'))
                page.wait_for_selector(wait_sel, timeout=15000)
                page.wait_for_timeout(500)
                sw = page.evaluate('document.documentElement.scrollWidth')
                iw = page.evaluate('window.innerWidth')
                h1 = page.inner_text('main h1')
                ok_overflow = sw <= iw
                if not ok_overflow:
                    fail(vp, f'{name}: horizontal overflow scrollWidth {sw} > innerWidth {iw}')
                if shot:
                    page.screenshot(path=str(SHOTS / f'{vp}_{name}.png'), full_page=full)
                res['pages'][name] = {'h1': h1, 'scrollWidth': sw, 'innerWidth': iw, 'overflow': not ok_overflow,
                                      'new_errors': errors[before:]}
                return h1

            visit('', 'overview')
            n_facts = page.locator('.fact').count()
            res['checks']['overview_facts'] = n_facts
            if not (4 <= n_facts <= 6):
                fail(vp, f'overview facts = {n_facts}')
            n_hubs = page.locator('.hub').count()
            res['checks']['overview_hubs'] = n_hubs
            if n_hubs != len(divisions):
                fail(vp, f'hubs {n_hubs}')

            # map
            visit('map', 'map', wait_sel='svg[data-testid=map-svg] path.district')
            n_paths = page.locator('svg[data-testid=map-svg] path.district').count()
            res['checks']['map_district_paths'] = n_paths
            if n_paths != n_dist:
                fail(vp, f'map paths {n_paths} != {n_dist}')
            fills1 = page.eval_on_selector_all('path.district', 'els => els.map(e => e.getAttribute("fill"))')
            page.locator('[data-metric-pick=gddp_current]').click()
            page.wait_for_timeout(300)
            fills2 = page.eval_on_selector_all('path.district', 'els => els.map(e => e.getAttribute("fill"))')
            changed = fills1 != fills2
            # also switch topic tab
            page.get_by_role('tab', name='Poverty').click()
            page.wait_for_timeout(300)
            fills3 = page.eval_on_selector_all('path.district', 'els => els.map(e => e.getAttribute("fill"))')
            res['checks']['metric_switch_changes_fills'] = changed and fills3 != fills2
            if not (changed and fills3 != fills2):
                fail(vp, 'metric switch did not change fills')
            n_div_labels = page.locator('.division-label').count()
            res['checks']['division_labels'] = n_div_labels
            page.screenshot(path=str(SHOTS / f'{vp}_map_poverty.png'), full_page=False)
            # hover tooltip
            page.locator('path.district[data-district=Gaya]').hover()
            page.wait_for_timeout(200)
            res['checks']['tooltip_visible'] = page.locator('.map-tip').count() == 1
            if not res['checks']['tooltip_visible']:
                fail(vp, 'tooltip missing')
            page.screenshot(path=str(SHOTS / f'{vp}_map_hover.png'), full_page=False)
            # click district
            page.locator('path.district[data-district=Gaya]').click()
            page.wait_for_selector('[data-testid=district-panel]')
            page.wait_for_timeout(300)
            panel_links = page.eval_on_selector_all('[data-testid=district-panel] a.cite', 'els => els.map(e => e.href)')
            ext = [l for l in panel_links if l.startswith('http') and '127.0.0.1' not in l]
            res['checks']['district_panel_source_links'] = len(ext)
            if len(ext) < 5:
                fail(vp, f'district panel has {len(ext)} source links')
            page.screenshot(path=str(SHOTS / f'{vp}_map_district.png'), full_page=False)
            # overlays
            page.locator('text=Show airports').click()
            page.locator('text=Show the NW-1 and NW-37 rivers').click()
            page.wait_for_selector('.overlays .ov-river', timeout=8000)
            res['checks']['overlays_airports'] = page.locator('.overlays .ov-air').count()
            res['checks']['overlays_rivers'] = page.locator('.overlays .ov-river').count()
            page.screenshot(path=str(SHOTS / f'{vp}_map_overlays.png'), full_page=False)
            # bihar-level only note
            res['checks']['state_note_rows'] = page.locator('.state-note tbody tr').count()

            # divisions
            visit('divisions', 'divisions', wait_sel='.div-card')
            res['checks']['division_cards'] = page.locator('.div-card').count()
            page.wait_for_function('document.querySelectorAll(".div-ident").length >= %d' % len(divisions))
            if page.locator('.div-card').count() != len(divisions):
                fail(vp, 'division cards count')
            page.screenshot(path=str(SHOTS / f'{vp}_divisions.png'), full_page=True)
            for d in divisions:
                visit('divisions/' + d, 'division_' + d, wait_sel='.timeline')
                rows = page.locator('[data-testid=compare-table] tbody tr').count()
                tl = page.locator('.timeline > li').count()
                kp = page.locator('.kpi').count()
                prop = page.locator('.proposal').count()
                res['checks'][f'division_{d}'] = {'compare_rows': rows, 'milestones': tl, 'kpis': kp, 'proposals': prop}
                if rows != master['divisions'][d]['n'] or tl != 4 or kp < 3 or prop < 1:
                    fail(vp, f'division {d} incomplete: {rows} rows, {tl} milestones, {kp} kpis, {prop} proposals')

            # districts
            visit('districts', 'districts', wait_sel='[data-testid=districts-table] tbody tr')
            all_rows = page.locator('[data-testid=districts-table] tbody tr').count()
            page.fill('#dsearch', 'gaya')
            page.wait_for_timeout(200)
            found = page.locator('[data-testid=districts-table] tbody tr').count()
            first = page.locator('[data-testid=districts-table] tbody tr:first-child th').inner_text()
            res['checks']['district_search'] = {'all': all_rows, 'filtered': found, 'first': first}
            if not (all_rows == n_dist and found == 1 and first == 'Gaya'):
                fail(vp, f'district search {all_rows}/{found}/{first}')
            page.fill('#dsearch', '')
            page.get_by_role('button', name='Output per person').click()
            page.wait_for_timeout(200)
            top = page.locator('[data-testid=districts-table] tbody tr:first-child th').inner_text()
            res['checks']['district_sort_top_per_capita'] = top
            if top != 'Patna':
                fail(vp, f'sort per-capita top = {top}')
            page.screenshot(path=str(SHOTS / f'{vp}_districts.png'), full_page=False)
            visit('districts/Gaya', 'district_Gaya', wait_sel='.fig-row')
            gl = page.eval_on_selector_all('a.cite', 'els => els.length')
            res['checks']['district_page_cite_links'] = gl
            if gl < 20:
                fail(vp, f'district page cite links {gl}')

            visit('connectivity', 'connectivity', wait_sel='[data-testid=airports-table]')
            note = page.inner_text('.notice')
            res['checks']['airports_gap_note'] = 'not obtained' in note.lower()
            if not res['checks']['airports_gap_note']:
                fail(vp, 'airports gap note missing')
            res['checks']['airport_rows'] = page.locator('[data-testid=airports-table] tbody tr').count()

            visit('methodology', 'methodology', wait_sel='[data-testid=cross-checks] tbody tr')
            n_checks = page.locator('[data-testid=cross-checks] tbody tr').count()
            res['checks']['cross_checks_rows'] = n_checks
            if n_checks != len(master['cross_source_checks']):
                fail(vp, f'cross checks {n_checks}')
            page.wait_for_selector('.tbl-small tbody tr')
            res['checks']['status_count_rows'] = page.locator('[data-testid=status-counts] tbody tr').count()

            visit('data-gaps', 'data_gaps', wait_sel='.gap-group')
            visit('sources', 'sources', wait_sel='.src-group h2')
            res['checks']['source_links'] = page.locator('.src-list a').count()
            if res['checks']['source_links'] < 40:
                fail(vp, f'source links {res["checks"]["source_links"]}')

            res['external_requests'] = sorted(set(external))
            res['errors'] = errors
            if external:
                fail(vp, f'external requests: {external[:3]}')
            if errors:
                fail(vp, f'{len(errors)} console/page errors: {errors[:3]}')
            ctx.close()
        browser.close()


if __name__ == '__main__':
    proc = start_preview()
    try:
        run()
    finally:
        stop(proc)
    results['passed'] = not results['failures']
    (ROOT / 'qa' / 'qa_result.json').write_text(json.dumps(results, indent=1))
    print('PASSED' if results['passed'] else 'FAILED', len(results['failures']), 'failures')
    sys.exit(0 if results['passed'] else 1)
