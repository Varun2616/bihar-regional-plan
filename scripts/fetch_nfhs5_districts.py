#!/usr/bin/env python3
"""Fetch all NFHS-5 (2019-21) Bihar District Fact Sheets via nfhsiips.in publication AJAX API.
Usage: .venv/bin/python -I scripts/fetch_nfhs5_districts.py
"""
import json, pathlib, time, urllib.parse
import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "sources" / "nfhs5_districts"
OUT.mkdir(parents=True, exist_ok=True)
B = "https://www.nfhsiips.in/js/ajax"
s = requests.Session()
s.headers.update({"User-Agent": "Mozilla/5.0", "Referer": "https://www.nfhsiips.in/nfhsuser/publication.php"})
names = json.loads((ROOT / "data" / "district_names.json").read_text())
alias = names["aliases"]

dl = s.post(f"{B}/ajax_getDistrictList.php", data={"nfhsphaseid": 5, "stateid": 4}, timeout=60).json()
manifest = {}
for d in dl:
    canon = alias.get(d["district_name"], d["district_name"])
    r = s.post(f"{B}/ajax_GetPublicationUploadedFile.php", data={"publicationid": 2, "nfhsphaseid": 5, "stateid": 4,
                                                                 "districtid": d["districtid"], "volumnid": ""}, timeout=60).json()
    url = ("https://www.nfhsiips.in/downloadFile.php?link=" + urllib.parse.quote(r["filename"]) +
           "&path=" + urllib.parse.quote(r["folderpath"], safe=""))
    f = OUT / f"{canon.replace(' ', '_')}.pdf"
    if not f.exists():
        body = s.get(url, timeout=120).content
        if body[:5] != b"%PDF-":
            print("FAIL", canon); manifest[canon] = {"url": url, "ok": False}; continue
        f.write_bytes(body)
        time.sleep(0.5)
    manifest[canon] = {"url": url, "file": str(f.relative_to(ROOT)), "ok": True, "nfhs_name": d["district_name"]}
    print("OK", canon)
(OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))
missing = set(names["districts"]) - {k for k, v in manifest.items() if v["ok"]}
print("count", sum(v["ok"] for v in manifest.values()), "missing", missing)
