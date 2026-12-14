#!/usr/bin/env python3
"""Load a (JS-gated) page in headless Chromium and print links matching a pattern.
Usage: .venv/bin/python -I scripts/pw_scrape_links.py URL PATTERN
"""
import sys
from playwright.sync_api import sync_playwright
url, pat = sys.argv[1], sys.argv[2].lower()
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    try:
        pg.goto(url, timeout=90000, wait_until="domcontentloaded"); pg.wait_for_timeout(5000)
    except Exception as e:
        print("ERR", str(e)[:150]); b.close(); sys.exit(1)
    for a in pg.query_selector_all("a"):
        h = a.get_attribute("href") or ""; t = " ".join((a.inner_text() or "").split())
        if pat in (h + " " + t).lower(): print(t[:90], "|", h)
    b.close()
