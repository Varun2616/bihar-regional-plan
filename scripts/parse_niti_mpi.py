#!/usr/bin/env python3
"""Parse NITI Aayog National MPI 2023 'Bihar: Overview of Districts' table (PDF p.108).
The page has an overlapping hidden Assam layer; rows are separated by exact char 'top' coordinate.
Output: data/raw_extracted/niti_mpi_2023_districts.{csv,json}
"""
import json, re, unicodedata, pathlib, collections
import pdfplumber, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAMES = json.loads((ROOT / "data/district_names.json").read_text())
CANON = set(NAMES["districts"])
ALIAS = NAMES["aliases"]
URL = "https://www.niti.gov.in/sites/default/files/2023-08/India-National-Multidimentional-Poverty-Index-2023.pdf"


def canon(n):
    n = unicodedata.normalize("NFKC", n).strip()
    return ALIAS.get(n, n) if ALIAS.get(n, n) in CANON else None


def main():
    pdf = pdfplumber.open(ROOT / "sources/niti_mpi_2023.pdf")
    page_no = None
    for i in range(95, 125):
        t = pdf.pages[i].extract_text() or ""
        if "Bihar: Overview of Districts" in t:
            page_no = i; break
    pg = pdf.pages[page_no]
    lines = collections.defaultdict(list)
    for ch in pg.chars:
        lines[round(ch["top"], 1)].append(ch)
    TOK = r"\d{1,2}\.\d{2}%|0\.\d{3}"
    # Cross-check set: Bihar headcount ratios (NFHS-4 & NFHS-5) from the clean bar chart page ('Bihar: Headcount Ratio').
    hc_page = next(i for i in range(page_no - 4, page_no) if "Bihar: Headcount Ratio" in (pdf.pages[i].extract_text() or ""))
    S = {float(v.rstrip("%")) for v in re.findall(r"\d{1,2}\.\d{2}%", pdf.pages[hc_page].extract_text())}
    rows = []
    for top, chs in lines.items():
        chs.sort(key=lambda c: c["x0"])
        rows.append((top, chs[0]["x0"], "".join(c["text"] for c in chs)))
    # Page has an overlapping Assam layer: Bihar names at x0~78, Assam at x0~72. Number rows interleave,
    # so each Bihar name takes the 6-value row within +-1.5pt whose two headcount ratios both appear on the chart page.
    names = [(t, re.split(TOK, txt)[0]) for t, x, txt in rows if 76 <= x <= 80 and canon(re.split(TOK, txt)[0])]
    nums = []
    for t, x, txt in rows:
        v = [float(z.rstrip("%")) for z in re.findall(TOK, txt)]
        if len(v) == 6:
            nums.append((t, v))
    out = {}
    for t, txt in names:
        cands = [v for nt, v in nums if abs(t - nt) <= 1.5 and v[0] in S and v[3] in S]
        if len(cands) != 1:
            print("WARN", txt, cands); continue
        vals = cands[0]
        name = canon(txt)
        out[name] = dict(district=name, nfhs4_headcount_pct=vals[0], nfhs4_intensity_pct=vals[1], nfhs4_mpi=vals[2],
                         nfhs5_headcount_pct=vals[3], nfhs5_intensity_pct=vals[4], nfhs5_mpi=vals[5],
                         page=page_no + 1, crosscheck_page=hc_page + 1, url=URL)
    missing = CANON - set(out)
    print("parsed", len(out), "missing", missing)
    df = pd.DataFrame(out.values()).sort_values("district")
    df.to_csv(ROOT / "data/raw_extracted/niti_mpi_2023_districts.csv", index=False)
    df.to_json(ROOT / "data/raw_extracted/niti_mpi_2023_districts.json", orient="records", indent=1)


if __name__ == "__main__":
    main()
