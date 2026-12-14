#!/usr/bin/env python3
"""Load a page in headless Chromium; print XHR/fetch/document responses and any URLs in page HTML matching PATTERN.
Usage: .venv/bin/python -I scripts/pw_netlog.py URL PATTERN"""
import sys, re
from playwright.sync_api import sync_playwright
url, pat = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--disable-dev-shm-usage"]); pg = b.new_page()
    pg.on("response", lambda r: print("NET", r.status, r.request.resource_type, r.url[:200]) if r.request.resource_type in ("xhr", "fetch") else None)
    pg.goto(url, timeout=120000, wait_until="domcontentloaded"); pg.wait_for_timeout(6000)
    for m in sorted(set(re.findall(r"""["'(]([^"'()\s]*%s[^"'()\s]*)["')]""" % pat, pg.content(), re.I))): print("HTML", m[:220])
    b.close()
