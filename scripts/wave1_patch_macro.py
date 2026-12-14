#!/usr/bin/env python3
"""Wave-1 independent value audit + patch for data/macro_fiscal.json (macro-fiscal-auditor). Idempotent.

Run:  scripts/safe.sh .venv/bin/python -I scripts/wave1_patch_macro.py

What it does
 1. Re-locates every state metric in the RAW text (RBI HSIS txt rows / PRS budget txt tables), NOT in the
    derived rbi_hsis_2025_26_bihar.json, re-parses the Bihar row(s), compares the whole series + latest value +
    PDF page, records "verified_against" (file:line) and, on mismatch, corrects the value and records "corrected_from".
 2. Re-locates ALL 38 district GDDP / per-capita GDDP values in des_district_details.json (raw DES DataLab
    responses; 5 districts additionally cross-checked against the PRS 2026-27 text) and writes verified_against.
 3. Price-basis audit: every GSDP/GSVA/NSDP/GDDP metric gets an explicit price_basis and a denominator that says
    "current prices" or "constant 2011-12 prices". District per-capita GDDP denominator = DES-estimate population,
    explicitly NOT Census 2011.
 4. Adds state metrics that were in the Pillar-1 scope and ARE present in the raw files (own tax revenue, capex,
    capital outlay, GFD, SCB offices, ASI factories/fixed capital, central transfers, debt/GSDP, SGST ...).
 5. projects_and_schemes: re-greps every evidence text in the PRS / MoCA / PIB txt files, fixes page, adds
    verified_against, stage label (proposal vs implemented), execution_bottleneck (quoted only if stated).
 6. Keeps GAPs explicit; updates _meta (patched_by + change list).
"""
import bisect
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw_extracted"
OUT = ROOT / "data" / "macro_fiscal.json"
REL = "data/raw_extracted/"

mf = json.loads(OUT.read_text(encoding="utf-8"))
district_keys_before = list(mf["districts"].keys())
names = json.loads((ROOT / "data" / "district_names.json").read_text(encoding="utf-8"))["districts"]

# ----------------------------------------------------------------------------------------------- helpers
def read_lines(fn):
    return (RAW / fn).read_text(encoding="utf-8", errors="replace").split("\n")


def squash(s):
    return re.sub(r"[\W_]+", "", s.lower())


class Doc:
    """Text file with line numbers, page lookup and whitespace/hyphen-insensitive substring search."""

    def __init__(self, fn, page_kind):
        self.fn = fn
        self.L = read_lines(fn)
        self.page = []  # page number (1-based) of each line
        pg = 1
        for l in self.L:
            if page_kind == "ff":
                pg += l.count("\f")
            elif page_kind == "marker":
                m = re.match(r"<<PAGE (\d+)>>", l)
                if m:
                    pg = int(m.group(1))
            self.page.append(pg)
        self.sq = [squash(l) for l in self.L]
        self.cum = []
        t = 0
        for s in self.sq:
            t += len(s)
            self.cum.append(t)
        self.full = "".join(self.sq)

    def ref(self, i0, i1=None):  # 0-based line indexes -> "file:Lx" or "file:Lx-Ly"
        a = i0 + 1
        b = (i1 if i1 is not None else i0) + 1
        return f"{REL}{self.fn}:L{a}" + (f"-{b}" if b != a else "")

    def find_contiguous(self, text):
        """Return (first_line_idx, last_line_idx) when text occurs contiguously (ignoring wraps/space/punct)."""
        q = squash(text)
        if not q:
            return None
        k = self.full.find(q)
        if k < 0:
            return None
        return bisect.bisect_right(self.cum, k), bisect.bisect_right(self.cum, k + len(q) - 1)

    def find_fragments(self, frags):
        """Each fragment must sit inside ONE raw line (two-column PDF layouts interleave columns); in order."""
        out, start = [], 0
        for f in frags:
            q = squash(f)
            for i in range(start, len(self.sq)):
                if q and q in self.sq[i]:
                    out.append(i)
                    start = i
                    break
            else:
                return None
        return out

    def find_line(self, pattern, start=0):
        rx = re.compile(pattern)
        for i in range(start, len(self.L)):
            if rx.search(self.L[i]):
                return i
        return None


def num(tok):
    t = tok.strip().replace(",", "")
    if t in ("-", "–", ".", ""):
        return None
    try:
        return float(t)
    except ValueError:
        return "ERR:" + tok


YEAR_RX = re.compile(r"(?<![\d,.])((?:19|20)\d{2}(?:[–-]\d{2})?)(?![\d,])")
STATE_STARTS = ("Andaman", "Andhra", "Arunachal", "NORTHERN", "Chandigarh", "Delhi", "Assam", "Bihar")

rbi = Doc("rbi_hsis_2025_26.txt", "ff")
prs26 = Doc("prs_bihar_budget_2026_27.txt", "marker")
moca = Doc("moca_annual_report_2025.txt", "ff")
pib = Doc("pib_doc2025915637501.txt", "ff")

RBI_HEADINGS = [(i, int(m.group(1))) for i, l in enumerate(rbi.L) if (m := re.match(r"\s*TABLE\s+(\d+)\s*:", l))]


def rbi_segments(n):
    """Bihar row of every printed segment of RBI HSIS table n: years, values, line index, header lines."""
    segs = []
    for k, (i, tn) in enumerate(RBI_HEADINGS):
        if tn != n:
            continue
        end = RBI_HEADINGS[k + 1][0] if k + 1 < len(RBI_HEADINGS) else i + 250
        hdr, bi, in_hdr = [], None, True
        for j in range(i, end):
            l = rbi.L[j]
            if re.match(r"\s*Bihar\b", l):
                bi = j
                break
            if j > i and l.strip().startswith(STATE_STARTS):
                in_hdr = False
            if in_hdr and j - i <= 14 and not re.search(r"Note|Base:|Figures for|relate to|^\s*\d{4}[–-]\d{2} to ", l):
                hdr.append((j, l))
        if bi is None:
            continue
        toks = rbi.L[bi].split()[1:]
        vals = [num(t) for t in toks]
        years = []
        for _, l in hdr:
            for y in YEAR_RX.findall(l):
                if y not in years:
                    years.append(y)
        years = sorted(years, key=lambda s: int(s[:4]))
        est = re.findall(r"\((A|RE|BE)\)", " ".join(l for _, l in hdr))
        hdr_text = " ".join(re.sub(r"\s+", " ", l.strip()) for _, l in hdr)
        segs.append(dict(table=n, heading=i, line=bi, years=years, vals=vals, est=est, hdr=hdr_text,
                         page=rbi.page[bi]))
    return segs


def rbi_series(n):
    ser, lines, errs, est_map, pages = {}, [], [], {}, []
    segs = rbi_segments(n)
    for s in segs:
        if len(s["years"]) != len(s["vals"]):
            errs.append(f"table {n} L{s['line']+1}: {len(s['years'])} year tokens vs {len(s['vals'])} values")
            continue
        if any(isinstance(v, str) for v in s["vals"]):
            errs.append(f"table {n} L{s['line']+1}: unparsable token")
            continue
        for y, v in zip(s["years"], s["vals"]):
            ser[y] = v
        if s["est"] and len(s["est"]) == 3:
            for y, e in zip(s["years"][-3:], s["est"]):
                est_map[y] = e
        lines.append((s["line"], s["years"][0], s["years"][-1]))
        pages.append(s["page"])
    return dict(series=ser, lines=lines, errs=errs, est=est_map, segs=segs, pages=pages)


def rbi_ref(lines, extra=""):
    return "; ".join(f"{REL}rbi_hsis_2025_26.txt:L{ln+1} (Bihar row, {a}..{b})" for ln, a, b in lines) + extra


def rbi_asi_series(n):
    """ASI tables 116/117: states are COLUMNS. Bihar = 5th data column (Andaman, Andhra, Arunachal, Assam, Bihar)."""
    i0 = next(i for i, tn in RBI_HEADINGS if tn == n)
    hdr = " ".join(re.sub(r"\s+", " ", rbi.L[j].strip()) for j in range(i0, i0 + 8))
    assert "Assam" in hdr and "Bihar" in hdr and hdr.index("Assam") < hdr.index("Bihar") < hdr.index("Chandigarh"), hdr
    ser, lines = {}, []
    seen_year_hdr = 0
    for j in range(i0 + 1, i0 + 60):
        l = rbi.L[j]
        if l.strip().startswith("Year"):
            seen_year_hdr += 1
            if seen_year_hdr == 2:
                break
        m = re.match(r"\s*(\d{4}-\d{2})\s+(.*)$", l)
        if m:
            toks = m.group(2).split()
            assert len(toks) == 9, (n, j + 1, toks)
            ser[m.group(1)] = num(toks[4])
            lines.append(j)
    return dict(series=ser, first=min(lines), last=max(lines), page=rbi.page[min(lines)], hdr=hdr)


def f(x):  # clean float / None
    return None if x is None else float(x)


def cite(value, unit, year, denominator, source_org, document, url, page, status, **kw):
    d = dict(value=value, unit=unit, year=year, denominator=denominator, source_org=source_org,
             document=document, url=url, page=page, status=status)
    d.update(kw)
    return d


RBI_ORG = "Reserve Bank of India"
RBI_DOC = "Handbook of Statistics on Indian States 2025-26"
RBI_URL = mf["state"]["gsdp_current"]["url"]
PRS_ORG = "PRS Legislative Research (analysis of Bihar Budget documents)"
PRS_DOC = "Bihar Budget Analysis 2026-27"
PRS_URL = mf["state"]["fiscal_budget_2026_27"]["Net Expenditure (E)"]["url"]

report = dict(mismatch=[], label_fix=[], added=[], verified=0, notes=[])
S = mf["state"]

# ----------------------------------------------------------------------------------------------- 1. RBI state metrics
UNIT_MAP = {"₹ Lakh": "INR_lakh", "₹ Crore": "INR_crore", "₹": "INR"}
DENOM = {  # explicit price-basis wording (task item 2)
    "gsdp_current": ("current", "GSDP at current prices (RBI Table 21 header '(Current Prices)', base year 2011-12 series), ₹ lakh"),
    "gsdp_constant_2011_12": ("constant_2011_12", "GSDP at constant 2011-12 prices (RBI Table 22 header '(Constant Prices)', base 2011-12), ₹ lakh"),
    "per_capita_nsdp_current": ("current", "Per capita NSDP at current prices, ₹ per person (RBI Table 19 header '(Current Prices)'; NSDP / population as compiled by NSO-MoSPI)"),
    "per_capita_nsdp_constant_2011_12": ("constant_2011_12", "Per capita NSDP at constant 2011-12 prices, ₹ per person (RBI Table 20 header '(Constant Prices)'; NSDP / population as compiled by NSO-MoSPI)"),
    "gsva_current": ("current", "Total GSVA at current prices (RBI Table 25 header '(Current Prices)', base 2011-12 series), ₹ lakh"),
    "gsva_crops_current": ("current", "GSVA from crop production only at current prices (RBI HSIS note: 'Agriculture sector includes only crop production'; livestock/forestry/fishing not in this table), ₹ lakh"),
    "gsva_industry_current": ("current", "GSVA industry (as defined in RBI Table 41) at current prices, ₹ lakh"),
    "gsva_manufacturing_current": ("current", "GSVA manufacturing at current prices (RBI Table 33), ₹ lakh"),
    "gsva_services_current": ("current", "GSVA services (as defined in RBI Table 49) at current prices, ₹ lakh"),
}
NOMINAL = {  # nominal stock/flow series: label explicitly
    "credit_deposit_ratio_sanction": "ratio (percent); SCB credit by place of SANCTION / SCB deposits, as at end-March 2026",
    "credit_deposit_ratio_utilisation": "ratio (percent); SCB credit by place of UTILISATION / SCB deposits, as at end-March 2026",
    "scb_deposits": "Deposits of scheduled commercial banks in Bihar, ₹ crore, amount outstanding as at end-March 2026 (nominal / current rupees)",
    "scb_credit": "Credit of scheduled commercial banks in Bihar, ₹ crore, amount outstanding as at end-March 2026 (nominal / current rupees)",
    "scb_credit_industry": "SCB credit to industry in Bihar, ₹ crore, amount outstanding as at end-March 2026 (nominal / current rupees)",
    "scb_credit_agriculture": "SCB credit to agriculture in Bihar, ₹ crore, amount outstanding as at end-March 2026 (nominal / current rupees)",
    "rrb_branches": "Number of Regional Rural Bank branches in Bihar as at end-March 2026 (count)",
    "exports_usd_mn": "Merchandise exports originating in Bihar, US$ million (nominal / current US$)",
    "rural_wage_agri_labour_men": "Average daily wage, men, general agricultural labourers, rural Bihar, ₹ per day (nominal / current rupees; RBI Table 113)",
    "rural_wage_construction_men": "Average daily wage, men, construction workers, rural Bihar, ₹ per day (nominal / current rupees; RBI Table 112)",
}

ADDED_RBI = {"own_tax_revenue_current", "gross_fiscal_deficit_current", "capital_expenditure_current", "capital_outlay_current",
             "scb_offices", "asi_factories", "asi_fixed_capital_current"}  # regenerated from raw in section 2 on every run
for key, m in list(S.items()):
    if key in ADDED_RBI:
        continue
    if not (isinstance(m, dict) and isinstance(m.get("table"), str) and m.get("source_org") == RBI_ORG):
        continue
    n = int(re.match(r"Table (\d+)", m["table"]).group(1))
    r = rbi_series(n)
    if r["errs"]:
        report["mismatch"].append(f"{key}: PARSE ERROR {r['errs']}")
        continue
    raw_ser, old_ser = r["series"], m.get("series", {})
    corr = {}
    for y, v in raw_ser.items():
        if y not in old_ser:
            corr[y] = None
        elif f(old_ser[y]) != f(v):
            corr[y] = old_ser[y]
    for y in list(old_ser):
        if y not in raw_ser:
            corr[y] = old_ser[y]
    if corr:
        m["series"] = {y: raw_ser[y] for y in sorted(raw_ser, key=lambda s: int(s[:4]))}
        m["corrected_from"] = dict(m.get("corrected_from", {}), series=corr)
        report["mismatch"].append(f"{key}: series differs from raw in {sorted(corr)}")
    last_year = max(raw_ser, key=lambda s: int(s[:4]))
    if f(m["value"]) != f(raw_ser[last_year]):
        m["corrected_from"] = dict(m.get("corrected_from", {}), value=m["value"])
        report["mismatch"].append(f"{key}: value {m['value']} != raw {raw_ser[last_year]} ({last_year})")
        m["value"] = raw_ser[last_year]
    # page = PDF page of the CONCLUDING segment (the one carrying the latest year)
    page = r["pages"][-1]
    if m.get("page") != page:
        m["corrected_from"] = dict(m.get("corrected_from", {}), page=m.get("page"))
        report["mismatch"].append(f"{key}: page {m.get('page')} != raw-text PDF page {page}")
        m["page"] = page
    # header checks
    hdr_all = " ".join(s["hdr"] for s in r["segs"])
    basis = "current" if "(Current Prices)" in hdr_all else "constant_2011_12" if "(Constant Prices)" in hdr_all else None
    hu = next((u for u in UNIT_MAP if f"({u})" in hdr_all), None)
    if hu and m["unit"] in UNIT_MAP.values() and UNIT_MAP[hu] != m["unit"]:
        m["corrected_from"] = dict(m.get("corrected_from", {}), unit=m["unit"])
        report["mismatch"].append(f"{key}: unit {m['unit']} != header {hu}")
        m["unit"] = UNIT_MAP[hu]
    if key in DENOM:
        want_basis, den = DENOM[key]
        if basis != want_basis:
            report["mismatch"].append(f"{key}: price basis in key '{want_basis}' != RBI header '{basis}'")
        if m["denominator"] != den:
            report["label_fix"].append(f"{key}: denominator now states '{want_basis}' explicitly")
        m["denominator"] = den
        m["price_basis"] = want_basis
        m["price_basis_check"] = f"RBI header text '{'(Current Prices)' if basis == 'current' else '(Constant Prices)'}' + 'Base: 2011-12' found at {rbi_ref(r['lines'][:1])}"
        m["unit_display"] = "₹ lakh" if m["unit"] == "INR_lakh" else "₹ per person"
    elif key in NOMINAL:
        if m["denominator"] != NOMINAL[key]:
            report["label_fix"].append(f"{key}: denominator/price wording made explicit")
        m["denominator"] = NOMINAL[key]
        m["price_basis"] = "not_applicable_ratio" if m["unit"] == "percent" else "nominal_current"
        if m["unit"] == "INR_crore":
            m["unit_display"] = "₹ crore"
    if key.startswith("credit_deposit") or key.startswith("scb_") or key == "rrb_branches":
        m["reference_date"] = "end-March 2026 (column '2026' of an 'as at end-March' table)"
    m["page_basis"] = "PDF page of the concluding table segment (RBI printed page = PDF page - 12)"
    m["verified_against"] = rbi_ref(r["lines"])
    m["verified_value_matches_raw"] = True
    report["verified"] += 1

# derived sector shares (recomputed from raw-verified series)
sh = S["gsva_sector_shares_current"]
tot = S["gsva_current"]["series"]["2025-26"]
calc = {"crops": S["gsva_crops_current"]["series"]["2025-26"] / tot * 100,
        "industry": S["gsva_industry_current"]["series"]["2025-26"] / tot * 100,
        "services": S["gsva_services_current"]["series"]["2025-26"] / tot * 100}
calc = {k: round(v, 1) for k, v in calc.items()}
calc["livestock_forestry_fishing_residual"] = round(100 - sum(calc.values()), 1)
if calc != sh["value"]:
    sh["corrected_from"] = dict(sh.get("corrected_from", {}), value=sh["value"])
    report["mismatch"].append(f"gsva_sector_shares_current: {sh['value']} != recomputed {calc}")
    sh["value"] = calc
sh["denominator"] = ("sector GSVA / total GSVA, all at current prices, 2025-26 (RBI Tables 25, 29 [crops only], 41, 49); "
                     "residual = 100 - listed sectors (livestock, forestry, fishing, mining-in-industry overlap not separately tabulated; "
                     "residual is a computed remainder, not an RBI-published number)")
sh["price_basis"] = "current"
sh["verified_against"] = ("recomputed from series verified at " + S["gsva_current"]["verified_against"].split(";")[-1].strip()
                          + " and the crops/industry/services tables (see those metrics)")
sh["note"] = "Derived (computed) share, STATE level only; no district sector split exists in obtained sources (see gaps)."
report["verified"] += 1

# ----------------------------------------------------------------------------------------------- 2. new RBI state metrics
def add_rbi_series(key, n, unit, unit_display, den, price_basis, extra_note=None, year_label=None, est=True):
    r = rbi_series(n)
    assert not r["errs"], r["errs"]
    ser = {}
    for y in sorted(r["series"], key=lambda s: int(s[:4])):
        lab = f"{y} ({r['est'][y]})" if (est and y in r["est"]) else y
        ser[lab] = r["series"][y]
    ly = list(ser)[-1]
    first_hdr = r["segs"][0]["hdr"]
    m = cite(ser[ly], unit, year_label or ly, den, RBI_ORG, RBI_DOC, RBI_URL, r["pages"][-1],
             "STATE_OR_REGION_ONLY", granularity="state (Bihar)",
             table=f"Table {n}: " + re.sub(r"\s+", " ", rbi.L[r['segs'][0]['heading']].split(":", 1)[1].strip()),
             series=ser, unit_display=unit_display, price_basis=price_basis,
             page_basis="PDF page of the concluding table segment (RBI printed page = PDF page - 12)",
             verified_against=rbi_ref(r["lines"]), verified_value_matches_raw=True)
    if r["est"]:
        m["estimate_type_note"] = "Per RBI table footnote: A = Actual, RE = Revised Estimates, BE = Budget Estimates; applied to the last three columns."
    if extra_note:
        m["note"] = extra_note
    S[key] = m
    report["added"].append(key)


add_rbi_series("own_tax_revenue_current", 164, "INR_crore", "₹ crore",
               "State's own tax revenue, ₹ crore, nominal/current rupees (RBI Table 164, State Finances data; latest column = 2025-26 BE)",
               "nominal_current", "Latest year is a Budget Estimate; vintage differs from PRS 2026-27 Table 6 (2024-25 actual 53,578 there vs RE 54,300 here).")
add_rbi_series("gross_fiscal_deficit_current", 160, "INR_crore", "₹ crore",
               "Gross fiscal deficit, ₹ crore, nominal (RBI Table 160; latest column = 2025-26 BE)", "nominal_current")
add_rbi_series("capital_expenditure_current", 169, "INR_crore", "₹ crore",
               "Capital expenditure, ₹ crore, nominal (RBI Table 169; latest column = 2025-26 BE)", "nominal_current")
add_rbi_series("capital_outlay_current", 170, "INR_crore", "₹ crore",
               "Capital outlay, ₹ crore, nominal (RBI Table 170; latest column = 2025-26 BE)", "nominal_current")
add_rbi_series("scb_offices", 148, "count", "number of offices",
               "Number of offices of scheduled commercial banks in Bihar as at end-March (RBI Table 148). Count only: no population denominator is published in this table, so NO per-lakh rate is computed here.",
               "not_applicable_count", est=False)
S["scb_offices"]["reference_date"] = "end-March 2026 (column '2026')"

# ASI (states are columns)
for key, n, unit, ud, den, pb in [
    ("asi_factories", 116, "count", "number of factories",
     "Number of factories, Annual Survey of Industries frame, Bihar (RBI Table 116; ASI reference year 2024-25). State total only - not a district count.", "not_applicable_count"),
    ("asi_fixed_capital_current", 117, "INR_lakh", "₹ lakh",
     "Fixed capital of ASI factories in Bihar, ₹ lakh, as reported (nominal / historical-cost rupees; RBI Table 117 carries no price-basis label). State total only.", "nominal_current")]:
    a = rbi_asi_series(n)
    ly = max(a["series"], key=lambda s: int(s[:4]))
    S[key] = cite(a["series"][ly], unit, ly, den, RBI_ORG, RBI_DOC, RBI_URL, a["page"], "STATE_OR_REGION_ONLY",
                  granularity="state (Bihar)", table=f"Table {n}: " + rbi.L[next(i for i, t in RBI_HEADINGS if t == n)].split(":", 1)[1].strip(),
                  series=a["series"], unit_display=ud, price_basis=pb,
                  source_micro="Annual Survey of Industries (ASI), MoSPI, as reproduced by RBI",
                  page_basis="PDF page of the FIRST segment (all states of the block A-D on one page; RBI prints states as columns)",
                  verified_against=f"{REL}rbi_hsis_2025_26.txt:L{a['first']+1}-{a['last']+1} (rows 2004-05..2024-25; Bihar = 5th value column after Andaman, Andhra, Arunachal, Assam)",
                  verified_value_matches_raw=True)
    report["added"].append(key)

# ----------------------------------------------------------------------------------------------- 3. PRS fiscal table audit (+ additions)
PRS_LABEL_DEN = {
    "Net Expenditure (E)": "Net expenditure = total expenditure excl. repayment of debt, ₹ crore, current (nominal) rupees; PRS Table 2",
    "Net Receipts (R)": "Net receipts = total receipts excl. borrowings, ₹ crore, current (nominal) rupees; PRS Table 2",
    "Fiscal Deficit (E-R)": "Fiscal deficit = Net expenditure - Net receipts, ₹ crore, current (nominal) rupees; PRS Table 2",
    "GSDP": "GSDP at current prices (Bihar budget projection, PRS Table 2 / text 'at current prices'), ₹ crore. NOT the RBI-HSIS series (different vintage)",
    "Total Expenditure": "Total expenditure incl. debt repayment, ₹ crore, current (nominal) rupees; PRS Table 2",
    "Revenue Expenditure": "Revenue expenditure, ₹ crore, current (nominal) rupees; PRS Table 3",
    "Capital Outlay": "Capital outlay, ₹ crore, current (nominal) rupees; PRS Table 3",
    "Salaries": "Committed expenditure: salaries, ₹ crore, current (nominal) rupees; PRS Table 4",
    "Pension": "Committed expenditure: pension, ₹ crore, current (nominal) rupees; PRS Table 4",
    "Interest payment": "Committed expenditure: interest payments, ₹ crore, current (nominal) rupees; PRS Table 4",
}
COLS = ["2024-25 Actuals", "2025-26 BE", "2025-26 RE", "2026-27 BE"]


def prs_row(label, start_after=0, lead=None):
    """First line that starts with label and has >=4 non-% numeric tokens -> 4 values (A, BE, RE, BE)."""
    for i in range(start_after, len(prs26.L)):
        l = prs26.L[i].strip()
        if l.startswith(label):
            toks = [t for t in l[len(label):].split() if not t.endswith("%")]
            vals = [num(t) for t in toks]
            if len(vals) >= 4 and all(isinstance(v, float) for v in vals[:4]):
                return i, vals[:4]
    return None, None


fb = S["fiscal_budget_2026_27"]
for label in [k for k in fb if k in PRS_LABEL_DEN]:  # rows added later (Table 6/7) are regenerated from raw on every run
    m = fb[label]
    i, vals = prs_row(label)
    if i is None:
        report["mismatch"].append(f"fiscal {label}: row not found in PRS text")
        continue
    raw = dict(zip(COLS, vals))
    if {k: f(v) for k, v in m["series"].items()} != raw:
        m["corrected_from"] = dict(m.get("corrected_from", {}), series=m["series"])
        report["mismatch"].append(f"fiscal {label}: series {m['series']} != raw {raw}")
        m["series"] = raw
    if f(m["value"]) != raw["2026-27 BE"]:
        m["corrected_from"] = dict(m.get("corrected_from", {}), value=m["value"])
        report["mismatch"].append(f"fiscal {label}: value {m['value']} != {raw['2026-27 BE']}")
        m["value"] = raw["2026-27 BE"]
    if m["page"] != prs26.page[i]:
        m["corrected_from"] = dict(m.get("corrected_from", {}), page=m["page"])
        report["mismatch"].append(f"fiscal {label}: page {m['page']} != {prs26.page[i]}")
        m["page"] = prs26.page[i]
    if m["denominator"] != PRS_LABEL_DEN[label]:
        report["label_fix"].append(f"fiscal {label}: denominator made explicit (current/nominal, ₹ crore)")
    m["denominator"] = PRS_LABEL_DEN[label]
    m["price_basis"] = "current"
    m["unit_display"] = "₹ crore"
    m["verified_against"] = prs26.ref(i) + f" (PRS page marker {prs26.page[i]})"
    m["verified_value_matches_raw"] = True
    report["verified"] += 1

# PRS GSDP wording check + cross-vintage note vs RBI
g = prs26.find_contiguous("Gross State Domestic Product (GSDP) of Bihar for 2026-27 (at current prices)")
assert g is not None, "PRS 'at current prices' wording not found"
fb["GSDP"]["price_basis_check"] = f"PRS text states 'GSDP ... (at current prices)' at {prs26.ref(*g)}"
fb["GSDP"]["cross_vintage_note"] = (
    "PRS (state budget) 2024-25 GSDP = ₹9,91,997 crore vs RBI HSIS 2024-25 GSDP = ₹9,90,49,185 lakh = ₹9,90,492 crore; "
    "PRS 2025-26 RE = ₹11,39,595 crore vs RBI HSIS 2025-26 = ₹11,07,07,165 lakh = ₹11,07,072 crore. "
    "Different vintages; do not mix in one ratio.")
# additions from Table 6 / Table 7
for label, den, key_note in [
    ("State's Own Tax", "State's own tax revenue, ₹ crore, current (nominal) rupees; PRS Table 6", None),
    ("State's Own Non-Tax", "State's own non-tax revenue, ₹ crore, current (nominal) rupees; PRS Table 6", None),
    ("Share in Central Taxes", "State's share in central taxes (devolution), ₹ crore, current (nominal) rupees; PRS Table 6", None),
    ("Grants-in-aid from Centre", "Grants-in-aid from the Centre, ₹ crore, current (nominal) rupees; PRS Table 6", None),
    ("Revenue Receipts", "Total revenue receipts, ₹ crore, current (nominal) rupees; PRS Table 6", None),
    ("State GST", "State GST (SGST) revenue accruing to Bihar, ₹ crore, current (nominal) rupees; PRS Table 7. This is the state's own SGST revenue, NOT total GST collections (CBIC) in Bihar", None)]:
    i, vals = prs_row(label)
    assert i is not None, label
    raw = dict(zip(COLS, vals))
    fb[label] = cite(raw["2026-27 BE"], "INR_crore", "2026-27 BE", den, PRS_ORG, PRS_DOC, PRS_URL, prs26.page[i],
                     "STATE_OR_REGION_ONLY", granularity="state (Bihar)", series=raw, price_basis="current",
                     unit_display="₹ crore", verified_against=prs26.ref(i) + f" (PRS page marker {prs26.page[i]})",
                     verified_value_matches_raw=True)
    report["added"].append("fiscal_budget_2026_27." + label)

# internal-consistency checks from the PRS text
own = fb["State's Own Tax"]["value"] + fb["State's Own Non-Tax"]["value"]
cen = fb["Share in Central Taxes"]["value"] + fb["Grants-in-aid from Centre"]["value"]
assert fb["Revenue Receipts"]["value"] == own + cen + 0 or abs(fb["Revenue Receipts"]["value"] - (own + cen)) < 1, (own, cen)


def text_metric(key, anchor, value, unit, unit_display, year, den, extra=None, page_override=None, doc=prs26):
    g = doc.find_contiguous(anchor)
    assert g is not None, f"anchor not found for {key}: {anchor}"
    S[key] = cite(value, unit, year, den, PRS_ORG, PRS_DOC, PRS_URL, doc.page[g[0]], "STATE_OR_REGION_ONLY",
                  granularity="state (Bihar)", unit_display=unit_display, price_basis="current" if unit == "INR_crore" else "not_applicable_ratio",
                  evidence_anchor=anchor, verified_against=doc.ref(*g) + f" (PRS page marker {doc.page[g[0]]})",
                  verified_value_matches_raw=True, **(extra or {}))
    report["added"].append(key)


text_metric("central_transfer_dependency_pct_of_revenue_receipts",
            "Rs 2,10,074 crore (74%) will come from the centre", 74.0, "percent", "% of revenue receipts", "2026-27 BE",
            "(State's share in central taxes + grants-in-aid from the Centre) / total revenue receipts, as stated by PRS (BE 2026-27); "
            "components stated: devolution 55% and grants 18% of revenue receipts",
            dict(components=dict(central_total_inr_crore=210074.0, share_in_central_taxes_inr_crore=fb["Share in Central Taxes"]["value"],
                                 grants_in_aid_inr_crore=fb["Grants-in-aid from Centre"]["value"],
                                 own_resources_inr_crore=75203.0, own_share_pct=26.0),
                 consistency_check="158,178 + 51,896 = 210,074 (matches stated centre total); 65,800 + 9,403 = 75,203 (matches stated own total)"))
assert abs(fb["Share in Central Taxes"]["value"] + fb["Grants-in-aid from Centre"]["value"] - 210074.0) < 1
assert abs(fb["State's Own Tax"]["value"] + fb["State's Own Non-Tax"]["value"] - 75203.0) < 1
text_metric("own_tax_revenue_pct_of_gsdp",
            "Own tax revenue as a percentage of GSDP is estimated at 5% in 2026-27", 5.0, "percent", "% of GSDP", "2026-27 BE",
            "State own tax revenue / GSDP at current prices (Bihar budget GSDP projection), as stated by PRS; PRS also states 5.2% (2025-26 RE) and 5.4% (2024-25 actual)")
text_metric("outstanding_liabilities_pct_of_gsdp",
            "At the end of 2026-27, the outstanding debt is estimated to be 34% of GSDP", 34.0, "percent", "% of GSDP", "end-2026-27 (BE)",
            "Outstanding liabilities (incl. public-account liabilities) / GSDP at current prices, as stated by PRS from Medium Term Fiscal Policy; "
            "PRS Figure 3 chart series is not machine-readable in the extract and is NOT transcribed")
text_metric("outstanding_guarantees_inr_crore",
            "outstanding guarantee is estimated to be Rs 32,008 crore", 32008.0, "INR_crore", "₹ crore", "end-March 2026 (estimate)",
            "Outstanding government guarantees (contingent liability), ₹ crore, nominal; PRS states this is about 2.4% of Bihar's GSDP")
text_metric("fiscal_deficit_pct_of_gsdp",
            "Fiscal deficit for 2026-27 is targeted at 3% of GSDP (Rs 39,112 crore)", 3.0, "percent", "% of GSDP", "2026-27 BE",
            "Gross fiscal deficit / GSDP at current prices, as stated by PRS; 2025-26 RE = 11.8%, 2024-25 actual = 4.2% (PRS Table 2)")
text_metric("per_capita_gsdp_current_prs_2024_25",
            "Bihar's per capita GSDP (at current prices) is estimated to be Rs 76,490", 76490.0, "INR", "₹ per person", "2024-25",
            "Per capita GSDP at current prices (GSDP, not NSDP) as quoted by PRS from MoSPI advance estimates. NOT comparable with RBI per_capita_nsdp_current (NSDP basis, different vintage)")
text_metric("per_capita_gdp_current_prs_2023_24",
            "Bihar's per capita GDP was Rs 68,624 in 2023-24", 68624.0, "INR", "₹ per person", "2023-24",
            "Per capita GDP at current prices as quoted by PRS (Bihar Economic Survey 2025-26 / MoSPI); all-India figure quoted: ₹2,15,935. NOT comparable with RBI per_capita_nsdp_current (NSDP basis)")
S["price_basis_note"] = ("All monetary values tagged: *_current / price_basis=current = current (nominal) prices; *_constant_2011_12 = constant 2011-12 prices. "
                         "RBI series are in ₹ lakh (GSDP/GSVA) or ₹ crore (bank/fiscal); PRS series are in ₹ crore. 1 crore = 100 lakh. "
                         "Never mix current and constant, and never mix RBI-HSIS and PRS budget GSDP vintages in one ratio.")

# ----------------------------------------------------------------------------------------------- 4. district audit
des = json.loads((RAW / "des_district_details.json").read_text(encoding="utf-8"))["districts"]
des_by_code = json.loads((RAW / "des_district_by_code.json").read_text(encoding="utf-8"))
SAMPLE = ["Araria", "Patna", "Begusarai", "Sheohar", "Gaya"]
# PRS 2026-27 text cross-check values (rounded in PRS)
PRS_PC = {"Patna": 241220, "Begusarai": 105600, "Sheohar": 38214, "Araria": 44134}
DEN_PC = ("GDDP at current prices / district population (DES estimate; the DES DataLab response does not publish the population used; "
          "it is NOT Census 2011 - raw 'populationCensus' in the same response is Census 2011 and is deliberately not used)")
DEN_GDDP = "Gross District Domestic Product at current prices, 2023-24 (not constant 2011-12 prices), ₹ lakh"


def _nm(x):
    return re.sub(r"[^a-z]", "", x.lower())


def resolve_des(d, code):
    """Raw DES response for district d. des_district_details.json (UI scrape) is cross-contaminated for 3 districts
    (Begusarai holds Banka's data, Khagaria holds Munger's, Banka is empty) so a response is accepted only if its own
    districtName AND request code agree with the district; otherwise the by-code response is used."""
    cands = []
    e = des[d]
    if e.get("request_url") and e["request_url"].endswith("districtCode=" + code) and "districtName" in e["data"] \
            and _nm(e["data"]["districtName"]).startswith(_nm(d)[:6]):
        cands.append((e["data"], e["request_url"], f"{REL}des_district_details.json:districts.{d}.data"))
    b = des_by_code.get(code)
    if b and _nm(b["districtName"]).startswith(_nm(d)[:6]):
        cands.append((b, f"https://statedata.bihar.gov.in/dataLab/getDistrictDetails?districtCode={code}",
                      f"{REL}des_district_by_code.json:{code}"))
    assert cands, f"no consistent raw DES response for {d}"
    if len(cands) == 2 and (cands[0][0]["gddpValue"], cands[0][0]["pci"]) != (cands[1][0]["gddpValue"], cands[1][0]["pci"]):
        report["mismatch"].append(f"{d}: raw DES responses disagree: {cands[0][2]} vs {cands[1][2]}")
    return cands[0]


dist_checked = 0
for d in names:
    node = mf["districts"][d]
    code = re.search(r"districtCode=(\d+)", node["gddp_current"]["url"]).group(1)
    raw, req, src_loc = resolve_des(d, code)
    gd = num(raw["gddpValue"].replace(" lakh", ""))
    pc = num(raw["pci"])
    for mkey, rv, rkey, den, unit, ud in [("gddp_current", gd, "gddpValue", DEN_GDDP, "INR_lakh", "₹ lakh"),
                                          ("per_capita_gddp_current", pc, "pci", DEN_PC, "INR", "₹ per person")]:
        m = node[mkey]
        if f(m["value"]) != f(rv):
            m["corrected_from"] = dict(m.get("corrected_from", {}), value=m["value"])
            report["mismatch"].append(f"{d}.{mkey}: {m['value']} != raw {rv}")
            m["value"] = rv
        if raw["year"] != m["year"]:
            report["mismatch"].append(f"{d}.{mkey}: year {m['year']} != raw {raw['year']}")
            m["year"] = raw["year"]
        if m["denominator"] != den:
            report["label_fix"].append(f"{d}.{mkey}: denominator rewritten") if d == names[0] else None
        m["denominator"] = den
        m["unit"] = unit
        m["unit_display"] = ud
        m["price_basis"] = "current"
        m["verified_against"] = f"{src_loc}.{rkey} (raw string '{raw[rkey]}'; request {req})" if "by_code" not in src_loc else f"{src_loc}.{rkey} (raw string '{raw[rkey]}'; request {req}; des_district_details.json entry for this district is empty or holds another district's response - see _meta.raw_source_defects)"
        if d in SAMPLE:
            m["sampled_audit"] = True
        if mkey == "per_capita_gddp_current" and d in PRS_PC:
            ok = abs(PRS_PC[d] - rv) <= 100  # PRS rounds to nearest hundred for large values
            hit = prs26.find_contiguous(f"Rs {PRS_PC[d]:,}".replace(",", ",")) or prs26.find_contiguous(f"{PRS_PC[d]:,}")
            m["second_source_check"] = dict(
                source="PRS Bihar Budget Analysis 2026-27 text (p.5)", prs_value=PRS_PC[d], matches_within_rounding=ok,
                prs_line=prs26.ref(*hit) if hit else None)
            if not ok:
                report["mismatch"].append(f"{d}: DES pci {rv} vs PRS {PRS_PC[d]}")
        dist_checked += 1
    # explicit constant-price GAP stays, with logging
    c = node["per_capita_gddp_constant_2011_12"]
    assert c["status"] == "GAP" and c["value"] is None
    c["price_basis"] = "constant_2011_12"
    c["reason"] = "DES DataLab 'Economic Indicators (2023-24)' returns GDDP/per-capita at current prices only; no district constant-2011-12 series in any obtained file"
    node["gddp_constant_2011_12"] = {"value": None, "status": "GAP", "metric": "GDDP at constant 2011-12 prices",
                                     "intended_granularity": "district", "price_basis": "constant_2011_12", "unit": "INR_lakh",
                                     "reason": c["reason"], "recommended_source": c["recommended_source"]}
contam = [d for d in names if "gddpValue" in des[d]["data"] and
          _nm(des[d]["data"].get("districtName", "")) [:6] != _nm(d)[:6] or "gddpValue" not in des[d]["data"]]
report["notes"].append("des_district_details.json raw-source defect (NOT a macro_fiscal error): responses for " + ", ".join(contam) +
                       " do not carry the right district's data; by-code responses used instead")
mf["_meta"]["raw_source_defects"] = [{
    "file": REL + "des_district_details.json", "districts_affected": contam,
    "defect": "UI-scrape cross-contamination: Begusarai entry holds Banka's response, Khagaria entry holds Munger's, Banka entry is empty",
    "resolution": "values verified against des_district_by_code.json (response districtName matches) and, for Begusarai, PRS 2026-27 p.5 text (Rs 1,05,600)",
    "action_for_other_agents": "do not read district GDDP/per-capita from des_district_details.json for these districts"}]
report["notes"].append(f"{dist_checked} district metric values re-located in raw DES JSON (38 districts x 2 metrics)")

# ----------------------------------------------------------------------------------------------- 5. projects_and_schemes
DOCS = {"Bihar Budget Analysis 2026-27": prs26, "Annual Report 2025": moca,
        "Bihar's Growing Wings of Air Connectivity (15 Sep 2025)": pib}
# clean evidence where the PDF text layer interleaves two columns; fragments must each sit inside ONE raw line
CLEAN = {
    "mukhyamantri_mahila_rojgar": dict(
        evidence=("The Mukhyamantri Mahila Rojgar Yojana was launched in September 2025. The Scheme aims to provide self-employment and "
                  "livelihood opportunities to women. Under the scheme, financial support is being provided to one woman from each family. "
                  "An initial grant of Rs 10,000 has been provided to 1.56 crore women. Financial support of up to two lakh rupees may be "
                  "provided upon starting an enterprise."),
        frags=["The Mukhyamantri Mahila Rojgar Yojana was launched", "in September 2025. The Scheme aims to provide self-",
               "employment and livelihood opportunities to women.", "Under the scheme, financial support is being provided",
               "to one woman from each family. An initial grant of Rs", "10,000 has been provided to 1.56 crore women.",
               "Financial support of up to two lakh rupees may be", "provided upon starting an enterprise."]),
    "udan_small_airports_bihar": dict(
        evidence=("Signed MoU on 30.06.2025 [between] Airports Authority of India and Bihar Government for Development of 06 selected Airports "
                  "under UDAN Scheme. The Airports are Birpur, Saharsa, Munger, Valmiki Nagar, Madhubani and Muzaffarpur."),
        frags=["Signed MoU on 30.06.2025", "Airports Authority of India and Bihar", "Government for Development of",
               "06 selected Airports under UDAN", "Scheme. The Airports are Birpur,", "Saharsa, Munger, Valmiki Nagar,",
               "Madhubani and Muzaffarpur."]),
}
STAGE = {
    "saat_nischay_3": ("proposal", "Budget-speech policy roadmap ('will implement ... 2025 and 2030'); a PROPOSAL / plan, not a delivered project"),
    "imc_gaya_phase2_akic": ("proposal", "'will be developed' - PROPOSAL announced in Budget 2026-27; no sanction, land or cost stated in obtained sources"),
    "expressways_ebus": ("proposal", "'will be built / will be converted / will be established' - PROPOSAL announced in Budget 2026-27"),
    "kisan_samman_state_topup": ("proposal", "'will launch' - PROPOSED state scheme announced in Budget 2026-27"),
    "mukhyamantri_mahila_rojgar": ("implemented_scheme", "Launched September 2025 per PRS; cash-transfer scheme already disbursing (1.56 crore women stated)"),
    "bihta_civil_enclave": ("under_construction", "Foundation stone laid 29.05.2025 (MoCA/PIB); not yet operational"),
    "patna_new_terminal": ("completed", "New terminal inaugurated 29.05.2025 (MoCA)"),
    "purnea_interim_terminal": ("completed", "Interim terminal building inaugurated 15.09.2025 (MoCA)"),
    "udan_small_airports_bihar": ("proposal", "MoU signed 30.06.2025 for DEVELOPMENT of 6 airports - agreement stage; no completion stated"),
}
NOT_STATED = "not stated in obtained sources"
proj = mf["projects_and_schemes"]
proj_keys = [k for k in proj if not k.startswith("_")]
nproj_ok = 0
for k in proj_keys:
    e = proj[k]
    doc = DOCS[e["document"]]
    old_page = e["page"]
    if k in CLEAN:
        fr = doc.find_fragments(CLEAN[k]["frags"])
        assert fr is not None, f"fragments not found for {k}"
        if "evidence_extract_raw" not in e:
            e["evidence_extract_raw"] = e["evidence"]
        e["evidence"] = CLEAN[k]["evidence"]
        e["evidence_note"] = ("Two-column PDF layout interleaves columns in the text layer; evidence re-assembled in reading order from "
                              "single-line fragments, each re-located in the raw file. evidence_extract_raw preserves the earlier garbled extract.")
        e["verified_against"] = doc.ref(min(fr), max(fr)) + f" (fragment match, {len(fr)} fragments)"
        pg = doc.page[fr[0]]
        mt = "fragment_match"
    else:
        g = doc.find_contiguous(e["evidence"])
        if g is None:
            e["status"] = "GAP"
            e["verified_against"] = None
            report["mismatch"].append(f"project {k}: evidence NOT found in {doc.fn} -> status set to GAP")
            continue
        e["verified_against"] = doc.ref(*g) + " (verbatim match, whitespace/hyphenation-insensitive)"
        pg = doc.page[g[0]]
        mt = "verbatim"
    e["match_type"] = mt
    if old_page != pg:
        e["corrected_from"] = dict(e.get("corrected_from", {}), page=old_page)
        report["mismatch"].append(f"project {k}: page {old_page} -> {pg}")
        e["page"] = pg
    e["page_basis"] = "PRS '<<PAGE n>>' marker" if doc is prs26 else "PDF page (form-feed count) of the raw text file"
    e["status"] = "VERIFIED"
    e["stage"], e["stage_basis"] = STAGE[k]
    e["is_proposal"] = STAGE[k][0] == "proposal"
    e.setdefault("execution_bottleneck", NOT_STATED)
    nproj_ok += 1

# the only execution-bottleneck-type statements actually present in the sources (state level, quoted)
bn = []
for tag, anchor, fr_note in [
    ("utilisation_certificates_pending",
     "CAG (2025) noted that as of March 2024, 49,649 utilisation certificates (UCs) were yet to be received, amounting to Rs 70,878 crore.",
     "State-level accountability bottleneck cited from CAG State Finances Audit Report 2023-24; NOT tied to any project in the inventory"),
    ("css_grants_realised_below_budget",
     "In 2024-25, as per actuals, grants for CSS were Rs 21,217 crore, 53% lower than the budget estimate for that year (Rs 45,370 crore).",
     "Centrally sponsored scheme grants realised well below budget; state level, not project specific"),
    ("budget_vs_actual_spending_gap",
     ["Revised estimate for expenditure has been significantly", "higher than budgeted amount for last few years. However,",
      "actual figures that are released later are significantly lower", "than the revised estimates"],
     "State-level pattern: RE overshoots, actuals fall back (PRS Table 1)"),
]:
    if isinstance(anchor, list):  # two-column layout: fragments each inside one raw line
        fr = prs26.find_fragments(anchor)
        assert fr is not None, anchor
        g, anchor = (min(fr), max(fr)), " ".join(anchor)
    else:
        g = prs26.find_contiguous(anchor)
    assert g is not None, anchor
    bn.append(dict(id=tag, quote=anchor, scope=fr_note, source_org=PRS_ORG, document=PRS_DOC, url=PRS_URL,
                   page=prs26.page[g[0]], verified_against=prs26.ref(*g), status="STATE_OR_REGION_ONLY", granularity="state (Bihar)"))
proj["_state_level_execution_bottlenecks_stated"] = bn
proj["_note"] = ("Per-project execution_bottleneck is 'not stated in obtained sources' unless the source text states one (none does for these 9 "
                 "entries). Entries with is_proposal=true are announcements/proposals, not delivered projects. "
                 "MoCA Annual Report text mentions 'growing congestion at Patna Airport' as the rationale for Bihta - a rationale, not an execution bottleneck.")

# ----------------------------------------------------------------------------------------------- 6. gaps
udy_ref = rbi.find_line(r"MSME Census tables awaiting source updates")
GAPS = {
    "Udyam MSME registrations by district": dict(
        intended_granularity="district", what_exists="nothing in obtained files (grep 'udyam' = 0 hits in all data/raw_extracted/*)",
        reason=("Udyam portal dashboard not fetched; RBI HSIS 2025-26 print edition omits its MSME Census tables ("
                f"{REL}rbi_hsis_2025_26.txt:L{udy_ref+1}: 'Four MSME Census tables awaiting source updates have been omitted from the print edition')"),
        recommended_source="udyamregistration.gov.in dashboard (state/district), Ministry of MSME; RBI DBIE MSME Census series"),
    "ASI factories by district": dict(
        intended_granularity="district",
        what_exists="STATE totals only: state.asi_factories (RBI Table 116) and state.asi_fixed_capital_current (Table 117)",
        reason="ASI published via RBI/MoSPI at state level in obtained files; district tabulation (ASI unit-level / MoSPI district tables) not obtained",
        recommended_source="MoSPI ASI 2023-24/2024-25 results; Bihar DES Statistical Abstract"),
    "GST collections by district": dict(
        intended_granularity="district",
        what_exists="state.fiscal_budget_2026_27['State GST'] (SGST revenue, PRS Table 7) only; no total GST collections (CBIC) for Bihar",
        reason="GST is not published at district level in any obtained file; state total gross GST collections not obtained",
        recommended_source="CBIC / GST Council state-wise collections; Bihar Commercial Taxes Dept"),
    "Petrol/diesel/LPG/fuel consumption by district": dict(
        intended_granularity="district", what_exists="nothing in obtained files", reason="PPAC data not fetched",
        recommended_source="PPAC (ppac.gov.in) state-wise sales; OMC district sales via Bihar Industries Dept"),
    "Bank branches per lakh population by district": dict(
        intended_granularity="district",
        what_exists="state.scb_offices (RBI Table 148, state count of SCB offices, count only) and state.rrb_branches; no district branch counts and no population denominator in the table",
        reason="RBI HSIS gives state-level office counts only; a per-lakh rate needs district branch counts (RBI BSR / SLBC) and an official population projection - not obtained, therefore NOT computed",
        recommended_source="RBI Basic Statistical Returns (BSR-1) district-wise; SLBC Bihar quarterly booklet; RGI population projections"),
    "District constant-price (2011-12) GDDP and per-capita GDDP": dict(
        intended_granularity="district", what_exists="district GDDP and per-capita GDDP at CURRENT prices 2023-24 (DES DataLab)",
        reason="DES DataLab returns current prices only; no district constant-price series obtained (state constant-price series exists in state.gsdp_constant_2011_12)",
        recommended_source="Bihar Economic Survey 2025-26 district income annex; DES Bihar 'District Domestic Product' publication"),
    "District GSVA sector split (agriculture/industry/services)": dict(
        intended_granularity="district", what_exists="STATE sector split only (state.gsva_*_current, gsva_sector_shares_current)",
        reason="no district GSVA by sector in any obtained file; state shares must NOT be scaled down to districts",
        recommended_source="DES Bihar district GDDP by sector (Economic Survey annex)"),
    "Central transfer dependency / own tax revenue by district": dict(
        intended_granularity="district", what_exists="state only (central_transfer_dependency_pct_of_revenue_receipts, own_tax_revenue_*)",
        reason="fiscal flows are published at state level; not apportioned to districts (would be interpolation)",
        recommended_source="Bihar Finance Dept district-wise expenditure (BIFMS); 16th Finance Commission report"),
    "BIADA land bank, satellite townships, scheme execution bottlenecks": dict(
        intended_granularity="district", what_exists="state-level budget bottlenecks quoted in projects_and_schemes._state_level_execution_bottlenecks_stated",
        reason="no official consolidated document obtained; per-project bottlenecks are not stated in the obtained sources",
        recommended_source="BIADA / Industries Dept Bihar; CAG audit reports; PRS/State Finance Dept scheme-wise utilisation"),
}
mf["gaps"] = [dict(value=None, status="GAP", metric=k, **v) for k, v in GAPS.items()]

# ----------------------------------------------------------------------------------------------- 7. checks + _meta
assert list(mf["districts"].keys()) == district_keys_before and len(district_keys_before) == 38 and set(district_keys_before) == set(names)
corr_keys = sorted(k for k, v in S.items() if isinstance(v, dict) and "corrected_from" in v)
corr_keys += sorted("fiscal." + k for k, v in fb.items() if "corrected_from" in v)
corr_keys += sorted("district." + d + "." + k for d in names for k, v in mf["districts"][d].items() if isinstance(v, dict) and "corrected_from" in v)
corr_keys += sorted("project." + k for k in proj_keys if "corrected_from" in proj[k])

n_state_verified = sum(1 for v in S.values() if isinstance(v, dict) and v.get("verified_against"))
n_fb_verified = sum(1 for v in fb.values() if v.get("verified_against"))
mf["_meta"].update({
    "patched_by": "scripts/wave1_patch_macro.py (macro-fiscal-auditor, wave-1 independent value audit; idempotent)",
    "audit_method": ("Raw RBI HSIS / PRS / MoCA / PIB text files re-parsed independently of data/raw_extracted/rbi_hsis_2025_26_bihar.json; "
                     "DES district values re-located in raw DataLab responses (des_district_details.json, des_district_by_code.json; response districtName + request code must agree) and, for 4 districts, in PRS 2026-27 text."),
    "audit_counts": {
        "state_metrics_with_verified_against": n_state_verified,
        "fiscal_budget_rows_verified": n_fb_verified,
        "district_metric_values_verified_in_raw_DES": 2 * len(names),
        "projects_verified": nproj_ok, "projects_total": len(proj_keys),
        "metrics_with_corrected_from": corr_keys,
        "numeric_value_or_series_corrections": sum(1 for k in corr_keys if k.startswith(("district.", "fiscal.")) or (k in S and any(x in S[k]["corrected_from"] for x in ("value", "series")))),
        "page_corrections": sum(1 for k in corr_keys if k.startswith("project.")),
    },
    "change_list": [
        "Re-located every RBI state metric series (whole series + latest value + PDF page) in raw rbi_hsis_2025_26.txt; recorded verified_against line refs",
        "Re-located all PRS fiscal_budget_2026_27 rows in prs_bihar_budget_2026_27.txt; page numbers re-derived from <<PAGE n>> markers",
        "Price basis: explicit price_basis + denominator wording ('current prices' / 'constant 2011-12 prices') on all GSDP/GSVA/NSDP/GDDP metrics; unit_display added",
        "District per-capita GDDP denominator rewritten: DES-estimate population, explicitly NOT Census 2011; district gddp_current labelled current 2023-24",
        "Added district gddp_constant_2011_12 explicit GAP node (38 districts)",
        "Added state metrics found in raw files: own_tax_revenue, gross_fiscal_deficit, capital_expenditure, capital_outlay (RBI T164/160/169/170), scb_offices (T148), asi_factories + asi_fixed_capital (T116/117), PRS Table 6/7 receipts incl. State GST, central_transfer_dependency, own_tax_pct_gsdp, outstanding_liabilities_pct_gsdp, guarantees, fiscal_deficit_pct_gsdp, PRS-quoted per-capita GSDP/GDP",
        "projects_and_schemes: evidence re-grepped in PRS/MoCA/PIB text; two garbled two-column extracts re-assembled (raw kept in evidence_extract_raw); stage + is_proposal labels; execution_bottleneck = 'not stated in obtained sources' (state-level quoted bottlenecks stored separately)",
        "gaps rebuilt: Udyam, ASI by district, GST by district, fuel, bank branches per lakh, district constant-price GDDP, district GSVA split, district fiscal flows, BIADA/bottlenecks",
    ],
    "mismatches_corrected_on_first_run": "see audit_counts.metrics_with_corrected_from (each has corrected_from)",
})
OUT.write_text(json.dumps(mf, ensure_ascii=False, indent=1), encoding="utf-8")

print(f"verified metrics this run: {report['verified']}; added: {len(report['added'])}")
print("MISMATCHES (this run):", len(report["mismatch"]))
for x in report["mismatch"]:
    print("  -", x)
print("LABEL FIXES (this run):", len(report["label_fix"]))
for x in report["label_fix"][:40]:
    print("  -", x)
print("NOTES:", report["notes"])
print("districts:", len(mf["districts"]), "unchanged keys:", list(mf["districts"]) == district_keys_before)
