---
name: 3d-gis-dashboard
description: Build the clutter-free 3D WebGL Bihar command center (React+TS+Vite+deck.gl+MapLibre) driven only by verified JSON.
---
# 3D GIS Dashboard

- Stack: Vite + React + TypeScript + deck.gl (`GeoJsonLayer` extruded, `PathLayer`/`TripsLayer`, `ScatterplotLayer`, `ColumnLayer`) + MapLibre GL basemap (no API key; fall back to blank dark background offline).
- Data: import `/data/verified_master_bihar.json`, `/data/bihar_38_districts.geojson`, Wave-3 strategy JSONs at build time (copied into `dashboard/public/data`). Zero hardcoded metric values in components.
- Layout: map = full-bleed (>=75% viewport). Slim top bar: metric selector, division fly-to, district search, Reality vs 2047 toggle. 4 KPI badges. Right slide-out inspector (hidden until click) with tabs Scorecard / Deficits & Disasters / Blueprint & Transit / Sources.
- Missing data: districts without a verified value render flat grey with "No official district data" — never fabricate.
- Every number shown in the drawer links to its `url`.
- QA: `npm run build`, preview, Playwright headless: zero console errors, layer toggles, fly-to, drawer.
