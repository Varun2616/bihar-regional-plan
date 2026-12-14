#!/usr/bin/env python3
"""Fetch district indicators (GDDP 2023-24 current prices, Census-2011 population/density/literacy, agri output, ...)
from the Bihar Directorate of Economics & Statistics DataLab (statedata.bihar.gov.in).
Uses the site exactly as a visitor does: clicks each district on its map and records the JSON the page itself requests.
Output: data/raw_extracted/des_district_details.json
Usage: scripts/safe.sh .venv/bin/python -I scripts/fetch_des_district_details.py
"""
import json, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://statedata.bihar.gov.in/dataLab/"
ALIAS = json.loads((ROOT / "data/district_names.json").read_text())["aliases"]
ALIAS.update({"Kaimur(Bhabua)": "Kaimur", "West_Champaran": "West Champaran", "East_Champaran": "East Champaran"})

out = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--disable-dev-shm-usage"])
    pg = b.new_page()
    got = {}
    def on_resp(r):
        if "getDistrictDetails" in r.url:
            try:
                got["last"] = (r.url, r.json())
            except Exception as e:
                got["last"] = (r.url, {"_error": str(e)})
    pg.on("response", on_resp)
    pg.goto(BASE, timeout=120000, wait_until="domcontentloaded")
    pg.wait_for_timeout(3000)
    codes = pg.eval_on_selector_all(".district", "els => [...new Set(els.map(e => e.dataset.district))]")
    for c in codes:
        got.clear()
        pg.locator(f'.district[data-district="{c}"]').first.click(force=True)
        for _ in range(40):
            if "last" in got:
                break
            pg.wait_for_timeout(250)
        url, data = got.get("last", (None, {"_error": "no response"}))
        name = ALIAS.get(c, c)
        out[name] = {"site_key": c, "request_url": url, "data": data}
        print(name, str(data)[:110])
        pg.wait_for_timeout(600)  # be polite
    b.close()

(ROOT / "data/raw_extracted/des_district_details.json").write_text(json.dumps(
    {"_meta": {"source_org": "Directorate of Economics & Statistics, Department of Planning & Development, Govt of Bihar",
               "url": BASE, "label_on_site": "Economic Indicators (2023-24)",
               "notes": "gddpValue = GDDP at current prices (Rs lakh), year field per record; population fields are Census 2011."},
     "districts": out}, indent=1, ensure_ascii=False))
print("count", sum("_error" not in v["data"] for v in out.values()))
