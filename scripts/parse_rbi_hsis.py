#!/usr/bin/env python3
"""Extract Bihar + All-India rows from RBI Handbook of Statistics on Indian States 2025-26 (pdftotext -layout output).
For each table segment (title line -> next title), records: table no/title, unit line, header line(s) holding
year/column labels, and the Bihar / All India rows parsed into values.
Output: data/raw_extracted/rbi_hsis_2025_26_bihar.json
"""
import json, re, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
TXT = ROOT / "data/raw_extracted/rbi_hsis_2025_26.txt"
URL = "https://rbidocs.rbi.org.in/rdocs/Publications/PDFs/0HSIS30112026_FL51CD1464EA2843638B1C96BC30BE2889.PDF"
TITLE = re.compile(r"^\s*TABLE (\d+)\s*:\s*(.+?)\s*$")
YEAR = re.compile(r"\b(?:19|20)\d\d(?:-\d\d)?\b")
VAL = re.compile(r"(?<![\w-])(-?[\d,]+(?:\.\d+)?|\.|-|NA|n\.a\.)(?![\w])")


def vals(s):
    out = []
    for v in VAL.findall(s):
        if v in (".", "-", "NA", "n.a."):
            out.append(None)
        else:
            out.append(float(v.replace(",", "")))
    return out


def main():
    lines = TXT.read_text().split("\n")
    page = 1
    segs, cur = [], None
    for i, l in enumerate(lines):
        page += l.count("\f")
        m = TITLE.match(l.replace("\f", ""))
        if m:
            cur = {"table_no": int(m.group(1)), "title": m.group(2), "pdf_page": page, "lines": []}
            segs.append(cur)
        elif cur is not None:
            cur["lines"].append(l.replace("\f", ""))
    out = {"_meta": {"source_org": "Reserve Bank of India", "document": "Handbook of Statistics on Indian States 2025-26",
                     "published": "2026-11-30", "url": URL, "granularity": "state"}, "segments": []}
    for s in segs:
        L = s["lines"][:80]
        unit = next((x.strip() for x in L[:6] if re.search(r"\(.*\)|Per|Rs|₹|crore|lakh|%|Base", x) and not YEAR.search(x)), None)
        hdr = [x.strip() for x in L if len(YEAR.findall(x)) >= 2 and not re.match(r"\s*(Bihar|All India)", x)][:2]
        rec = {k: s[k] for k in ("table_no", "title", "pdf_page")}
        rec.update(unit=unit, header=hdr,
                   extra_header=[x.strip() for x in L[:8] if x.strip() and not YEAR.search(x) and x.strip() != unit][:4])
        for lab, pat in (("bihar", r"^\s*Bihar\b"), ("all_india", r"^\s*(All[- ]India|ALL INDIA|India)\b")):
            row = next((x for x in L if re.match(pat, x)), None)
            if row:
                rec[lab] = vals(re.sub(pat, "", row))
                years = YEAR.findall(hdr[0]) if hdr else []
                if years and len(years) == len(rec[lab]):
                    rec[lab + "_by_year"] = dict(zip(years, rec[lab]))
        if "bihar" in rec:
            out["segments"].append(rec)
    (ROOT / "data/raw_extracted/rbi_hsis_2025_26_bihar.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(len(segs), "segments;", len(out["segments"]), "with Bihar row;",
          sum("bihar_by_year" in r for r in out["segments"]), "year-aligned")


if __name__ == "__main__":
    main()
