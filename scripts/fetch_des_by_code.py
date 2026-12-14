#!/usr/bin/env python3
"""Supplement to fetch_des_district_details.py: invoke the DataLab page's own showDistrictData(code) for codes 190-250
to recover districts whose map shapes point at the wrong code (Khagaria) or failed (Banka). Polite 0.6 s spacing.
Output: data/raw_extracted/des_district_by_code.json
"""
import json, pathlib
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--disable-dev-shm-usage"]); pg = b.new_page()
    got = {}
    pg.on("response", lambda r: got.__setitem__(r.url.split("=")[-1], r) if "getDistrictDetails" in r.url else None)
    pg.goto("https://statedata.bihar.gov.in/dataLab/", timeout=120000, wait_until="domcontentloaded"); pg.wait_for_timeout(3000)
    for code in range(190, 251):
        pg.evaluate("c => showDistrictData(String(c))", code)
        for _ in range(30):
            if str(code) in got: break
            pg.wait_for_timeout(200)
        r = got.get(str(code))
        try:
            j = r.json() if r else None
        except Exception:
            j = None
        if j and j.get("districtName"):
            res[code] = j; print(code, j["districtName"], j.get("pci"), j.get("populationCensus"))
        pg.wait_for_timeout(600)
    b.close()
(ROOT / "data/raw_extracted/des_district_by_code.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
