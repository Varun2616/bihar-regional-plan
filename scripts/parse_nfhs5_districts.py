#!/usr/bin/env python3
"""Parse NFHS-5 Bihar district (and state) fact sheets into tidy rows.
Output: data/raw_extracted/nfhs5_districts.csv/.json  (district, ind_no, indicator, nfhs5, nfhs4, page, url)
Usage: .venv/bin/python -I scripts/parse_nfhs5_districts.py
"""
import json, re, pathlib
import pdfplumber, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
man = json.loads((ROOT / "sources/nfhs5_districts/manifest.json").read_text())
VAL = r"(\(?[\d,]+\.?\d*\)?|na|\*)"
ROW = re.compile(rf"^(\d{{1,3}})\.\s+(.*?)\s+{VAL}\s+{VAL}$")


def parse_val(v):
    if v in ("na", "*"):
        return None, v
    flag = "small_sample_25_49" if v.startswith("(") else None
    return float(v.strip("()").replace(",", "")), flag


def parse(path, ncols=2):
    rows = []
    with pdfplumber.open(path) as pdf:
        for pi, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            if "Key Indicators" not in text and "Indicators" not in text[:300]:
                continue
            pending = None
            for line in text.splitlines():
                line = line.strip()
                if pending and not re.match(r"^\d{1,3}\.\s", line):
                    line = pending + " " + line
                    pending = None
                m = ROW.match(line)
                if m:
                    no, name, v5, v4 = m.groups()
                    name = re.sub(r"(\D)\d{1,2}(,\s*\d{1,2})?\s*\(", r"\1 (", name)  # strip footnote marks
                    a, f5 = parse_val(v5); b, f4 = parse_val(v4)
                    rows.append(dict(ind_no=int(no), indicator=name.strip(), nfhs5=a, nfhs4=b, flag5=f5, page=pi + 1))
                elif re.match(r"^\d{1,3}\.\s", line):
                    pending = line
    # dedupe by ind_no keep first
    seen, out = set(), []
    for r in rows:
        if r["ind_no"] not in seen:
            seen.add(r["ind_no"]); out.append(r)
    return out


def main():
    allrows = []
    for d, m in man.items():
        rows = parse(ROOT / m["file"])
        for r in rows:
            r.update(district=d, url=m["url"])
        allrows += rows
        print(d, len(rows))
    df = pd.DataFrame(allrows)
    out = ROOT / "data/raw_extracted/nfhs5_districts"
    df.to_csv(f"{out}.csv", index=False)
    df.to_json(f"{out}.json", orient="records", indent=1)
    print(df.groupby("district").size().describe())


if __name__ == "__main__":
    main()
