#!/usr/bin/env python3
"""Phase 1: download primary official sources, validate, log.

Usage: .venv/bin/python -I scripts/fetch_and_parse.py [--only KEY ...]
Downloads go to sources/ (untrusted). Results logged to data/raw_extracted/fetch_log.json.
Parsing of each document is done by scripts/parse_*.py.
"""
import json, sys, time, re, pathlib, urllib.parse
import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "sources"
LOG = ROOT / "data" / "raw_extracted" / "fetch_log.json"
MAX_BYTES = 60 * 1024 * 1024  # guard: machine has ~9 GB disk free and 7.4 GB RAM
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")

TARGETS = {
    "geojson_bihar": ("https://raw.githubusercontent.com/sssmartsearch/India_Boundary_Updated/master/bihar.json", "geojson"),
    "plfs_2025_annual": ("https://www.mospi.gov.in/uploads/publications_reports/publications_reports1780040415321_0624fb13-fb47-40bc-b470-7c7e9635c3ef_PLFS_2025_F_REV_29052026.pdf", "pdf"),
    "plfs_2025_press": ("https://www.mospi.gov.in/uploads/latestReleases/latest_release_1774607827733_3e8964a9-268b-4cc9-ad65-cfc8a9e32f08_Press_note_AR_PLFS_2025_23032025_V2.1_26032026_final.pdf", "pdf"),
    "nfhs6_factsheets": ("https://www.nfhsiips.in/nfhsuser/assets/National%20Family%20Health%20Survey%20(NFHS-6)%202023-2024%20Fact%20Sheets.pdf", "pdf"),
    "nfhs5_bihar_state": ("https://www.nfhsiips.in/downloadFile.php?link=NFHS-5_StateAndUTFact_Bihar__Bihar.pdf&path=assets%2Fpublication%2FNFHS-5%2FStateAndUTFact%2FBihar%2F", "pdf"),
    "niti_mpi_2023": ("https://www.niti.gov.in/sites/default/files/2023-08/India-National-Multidimentional-Poverty-Index-2023.pdf", "pdf"),
    "niti_mpi_2024_dp": ("https://www.niti.gov.in/sites/default/files/2024-01/MPI-22_NITI-Aayog20254.pdf", "pdf"),
    "prs_bihar_budget_2026_27": ("https://prsindia.org/files/budget/budget_state/bihar/2026/Budget_Analysis_2026-27-Bihar.pdf", "pdf"),
    "prs_bihar_budget_2025_26": ("https://prsindia.org/files/budget/budget_state/bihar/2025/Bihar_Budget_Analysis_2025-26.pdf", "pdf"),
}
EXTRA = json.loads((ROOT / "scripts" / "extra_targets.json").read_text()) if (ROOT / "scripts" / "extra_targets.json").exists() else {}
TARGETS.update({k: tuple(v) for k, v in EXTRA.items()})


def validate(kind, body):
    if kind == "pdf":
        return body[:5] == b"%PDF-", "pdf magic"
    if kind == "geojson":
        try:
            j = json.loads(body)
            n = len(j.get("features", []))
            return n >= 38, f"{n} features"
        except Exception as e:
            return False, f"bad json {e}"
    if kind in ("xlsx", "zip"):
        return body[:2] == b"PK", "zip magic"
    if kind == "html":
        return b"<html" in body[:2000].lower(), "html"
    return len(body) > 0, "nonempty"


def fetch_requests(url):
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "*/*", "Accept-Language": "en-IN,en;q=0.9"})
    if "rbi.org.in" in url:
        s.headers["Referer"] = "https://www.rbi.org.in/Scripts/AnnualPublications.aspx?head=Handbook%20of%20Statistics%20on%20Indian%20States"
    r = s.get(url, timeout=120, allow_redirects=True, stream=True)
    buf = bytearray()
    for chunk in r.iter_content(1 << 20):
        buf += chunk
        if len(buf) > MAX_BYTES:
            r.close()
            raise RuntimeError(f"exceeds size cap {MAX_BYTES >> 20} MB (disk/memory guard)")
    return r.status_code, bytes(buf)


def fetch_playwright(url):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(user_agent=UA, accept_downloads=True)
        page = ctx.new_page()
        try:
            r = ctx.request.get(url, timeout=120000)
            body = r.body()
            code = r.status
        finally:
            b.close()
    return code, body


def ext(kind):
    return {"pdf": ".pdf", "geojson": ".geojson", "xlsx": ".xlsx", "html": ".html", "zip": ".zip"}.get(kind, ".bin")


def main(only=None):
    SRC.mkdir(exist_ok=True)
    log = json.loads(LOG.read_text()) if LOG.exists() else {}
    for key, (url, kind) in TARGETS.items():
        if only and key not in only:
            continue
        out = SRC / f"{key}{ext(kind)}"
        if out.exists() and log.get(key, {}).get("ok"):
            print(f"[skip] {key}")
            continue
        rec = {"url": url, "kind": kind, "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
        for method, fn in (("requests", fetch_requests),):  # playwright fallback disabled: buffers whole body in RAM
            try:
                code, body = fn(url)
                ok, why = validate(kind, body)
                rec.update(method=method, http=code, bytes=len(body), check=why, ok=bool(ok and code == 200))
                if rec["ok"]:
                    out.write_bytes(body)
                    rec["file"] = str(out.relative_to(ROOT))
                    break
            except Exception as e:
                rec.update(method=method, ok=False, error=repr(e)[:300])
        print(f"[{'OK ' if rec['ok'] else 'ERR'}] {key}: {rec.get('http')} {rec.get('check')} {rec.get('error','')}")
        log[key] = rec
        LOG.write_text(json.dumps(log, indent=2))


if __name__ == "__main__":
    args = sys.argv[1:]
    main(set(args[1:]) if args[:1] == ["--only"] else None)
