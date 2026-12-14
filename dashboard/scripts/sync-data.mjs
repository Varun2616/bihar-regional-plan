// Copies the verified JSON inputs into public/data/ and turns two markdown tables into small JSON files.
// This is the only data path of the app: the browser fetches /data/*.json at runtime.
// Nothing is generated, estimated or edited here.
import { copyFileSync, mkdirSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '..', '..');
const out = resolve(here, '..', 'public', 'data');
mkdirSync(out, { recursive: true });

const files = [
  ['data/verified_master_bihar.json', 'verified_master_bihar.json'],
  ['data/bihar_38_districts.geojson', 'bihar_38_districts.geojson'],
  ['reports/strategy_north_bihar.json', 'strategy_north_bihar.json'],
  ['reports/strategy_south_central_bihar.json', 'strategy_south_central_bihar.json'],
  ['reports/connectivity_aviation_waterways.json', 'connectivity_aviation_waterways.json'],
];
let missing = 0;
for (const [src, dst] of files) {
  const s = resolve(root, src);
  if (!existsSync(s)) { console.error('[sync] MISSING input', s); missing++; continue; }
  copyFileSync(s, resolve(out, dst));
  console.log('[sync]', src, '->', 'public/data/' + dst);
}

// Markdown table rows -> arrays of cells
function tableRows(md, headingStart) {
  const lines = md.split('\n');
  const i = lines.findIndex((l) => l.startsWith(headingStart));
  if (i < 0) return [];
  const rows = [];
  for (let j = i + 1; j < lines.length; j++) {
    const l = lines[j];
    if (l.startsWith('## ') || l.startsWith('# ')) break;
    if (!l.startsWith('|')) continue;
    const cells = l.replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
    if (cells.every((c) => /^-+$/.test(c))) continue;
    rows.push(cells);
  }
  return rows.slice(1); // drop header row
}

const idx = resolve(root, 'data/raw_extracted/SOURCES_INDEX.md');
if (existsSync(idx)) {
  const rows = tableRows(readFileSync(idx, 'utf8'), '## Fetch log');
  const fetches = rows.map(([key, status, url]) => ({ key, status, url }));
  writeFileSync(resolve(out, 'sources_index.json'), JSON.stringify({ fetches }, null, 1));
  console.log('[sync] SOURCES_INDEX.md ->', fetches.length, 'fetch log rows');
} else { console.error('[sync] MISSING', idx); missing++; }

const audit = resolve(root, 'reports/data_gaps_audit.md');
if (existsSync(audit)) {
  const rows = tableRows(readFileSync(audit, 'utf8'), '## 6. Raw-source defects');
  const defects = rows.map(([item, detail, handling]) => ({ item, detail, handling }));
  writeFileSync(resolve(out, 'audit_defects.json'), JSON.stringify({ defects }, null, 1));
  console.log('[sync] data_gaps_audit.md ->', defects.length, 'defect rows');
} else { console.error('[sync] MISSING', audit); missing++; }

if (missing) process.exit(1);
