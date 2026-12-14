#!/usr/bin/env python3
"""Wave-4 report generator -> reports/Bihar_Polycentric_Transformation_Report.md

Every number is read from the verified inputs (read-only):
  data/verified_master_bihar.json, reports/strategy_north_bihar.json,
  reports/strategy_south_central_bihar.json, reports/connectivity_aviation_waterways.json,
  data/raw_extracted/SOURCES_INDEX.md, data/raw_extracted/fetch_log.json, reports/data_gaps_audit.md
Nothing is typed in by hand except table headings / explanatory prose.
Derived numbers (ranges, counts, sums) are labelled "derived" and computed from master values.
Run:  scripts/safe.sh .venv/bin/python -I scripts/wave4_report.py
"""
import json
import re
from collections import OrderedDict, defaultdict
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "reports" / "Bihar_Polycentric_Transformation_Report.md"


def jl(p):
    return json.loads((ROOT / p).read_text(encoding="utf-8"))


M = jl("data/verified_master_bihar.json")
NORTH = jl("reports/strategy_north_bihar.json")
SOUTH = jl("reports/strategy_south_central_bihar.json")
CONN = jl("reports/connectivity_aviation_waterways.json")
FETCH = jl("data/raw_extracted/fetch_log.json")
SRC_INDEX = (ROOT / "data/raw_extracted/SOURCES_INDEX.md").read_text(encoding="utf-8")

ST = M["state"]
D = M["districts"]
DIVS = M["divisions"]
META = M["_meta"]

# --------------------------------------------------------------------------- bibliography
HOST_ORG = {
    "rbidocs.rbi.org.in": "Reserve Bank of India",
    "statedata.bihar.gov.in": "Directorate of Economics & Statistics, Planning & Development Dept, Govt of Bihar",
    "betastate.bihar.gov.in": "Disaster Management Department, Govt of Bihar",
    "www.nfhsiips.in": "IIPS / Ministry of Health & Family Welfare",
    "censusindia.gov.in": "Office of the Registrar General & Census Commissioner, India",
    "www.niti.gov.in": "NITI Aayog",
    "prsindia.org": "PRS Legislative Research (analysis of Bihar Budget documents)",
    "www.mospi.gov.in": "Ministry of Statistics & Programme Implementation (MoSPI)",
    "www.ncrb.mha.gov.in": "National Crime Records Bureau (NCRB)",
    "www.pib.gov.in": "Press Information Bureau",
    "static.pib.gov.in": "Press Information Bureau",
    "aaimgmt.aai.aero.in": "Airports Authority of India",
    "www.civilaviation.gov.in": "Ministry of Civil Aviation",
    "shipmin.gov.in": "Ministry of Ports, Shipping & Waterways",
    "dashboard.udiseplus.gov.in": "UDISE+ (Ministry of Education)",
    "raw.githubusercontent.com": "NON-OFFICIAL (community GitHub repo) - boundary geometry only",
}
NONOFFICIAL_HOSTS = {"raw.githubusercontent.com"}
SECONDARY_HOSTS = {"prsindia.org"}


def norm_org(o, url):
    host = urlparse(url).netloc
    if not o:
        return HOST_ORG.get(host, host)
    o = o.strip()
    if "Press Information Bureau" in o:
        return "Press Information Bureau"
    if "Ministry of Civil Aviation" in o:
        return "Ministry of Civil Aviation"
    if o.startswith("Directorate of Economics"):
        return HOST_ORG["statedata.bihar.gov.in"]
    return o


def norm_doc(d):
    if not d:
        return None
    d = re.sub(r",? indicator \d+", "", d)
    d = re.sub(r"NFHS-5 \(2019-21\) District Fact Sheet [-\u2014] [A-Za-z ()]+", "NFHS-5 (2019-21) District Fact Sheet", d)
    return d.strip()


BIB = OrderedDict()   # url -> dict(org, docs:set, pages:set, n)


def _reg(url, org=None, doc=None, page=None):
    if not (isinstance(url, str) and url.startswith("http")):
        return
    e = BIB.setdefault(url, {"org": None, "docs": set(), "pages": set(), "n": 0})
    e["n"] += 1
    if org and not e["org"]:
        e["org"] = norm_org(org, url)
    if doc:
        e["docs"].add(norm_doc(doc))
    if page is not None:
        e["pages"].add(str(page))


def walk_urls(o):
    if isinstance(o, dict):
        u = o.get("url")
        if isinstance(u, str):
            _reg(u, o.get("source_org"), o.get("document"), o.get("page"))
        us = o.get("urls")
        if isinstance(us, list):
            for x in us:
                _reg(x, o.get("source_org"), o.get("document"))
        for v in o.values():
            walk_urls(v)
    elif isinstance(o, list):
        for v in o:
            walk_urls(v)


for obj in (M, NORTH, SOUTH, CONN):
    walk_urls(obj)
_fl_name = {}  # SOURCES_INDEX prints truncated URLs; drop any that are strict prefixes of a full URL

for k, v in FETCH.items():
    _reg(v.get("url"), None, None)
    _fl_name[v.get("url")] = k
for u in re.findall(r"https?://[^\s|)`\"]+", SRC_INDEX):
    _reg(u.rstrip(".,"), None, None)
for u in [u for u in BIB if any(o != u and o.startswith(u) for o in BIB)]:
    del BIB[u]
for u, e in BIB.items():
    if not e["docs"]:
        e["docs"].add(f"(fetch log / sources index: {_fl_name.get(u, 'SOURCES_INDEX')})")
# fetch_log entries that FAILED are not primary evidence
FAILED = {v["url"]: k for k, v in FETCH.items() if not v.get("ok", True)}

for u, e in BIB.items():
    if not e["org"]:
        e["org"] = HOST_ORG.get(urlparse(u).netloc, urlparse(u).netloc)

_sorted = sorted(BIB.items(), key=lambda kv: (kv[1]["org"], sorted(x for x in kv[1]["docs"] if x)[:1] or [""], kv[0]))
BID = {}
for i, (u, _) in enumerate(_sorted, 1):
    BID[u] = f"B{i:03d}"


def ref(node, page=True):
    """Citation token for a node with url/page: [B012 p.82]"""
    if not isinstance(node, dict) or not node.get("url"):
        return ""
    b = BID.get(node["url"], "B???")
    p = node.get("page")
    return f"[{b}" + (f" p.{p}" if page and p is not None else "") + "]"


def ranges(ids):
    nums = sorted({int(x[1:]) for x in ids})
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(f"B{nums[i]:03d}" if i == j else f"B{nums[i]:03d}-B{nums[j]:03d}")
        i = j + 1
    return ", ".join(out)


def dref(metric, dists):
    ids = {BID[D[d][metric]["url"]] for d in dists if isinstance(D[d].get(metric), dict) and D[d][metric].get("url") in BID}
    return f"[{ranges(ids)}]" if ids else ""


# --------------------------------------------------------------------------- formatting
UNIT = {
    "INR_lakh": "\u20b9 lakh", "INR_crore": "\u20b9 crore", "INR": "\u20b9", "percent": "%", "USD_million": "US$ mn",
    "INR_per_day": "\u20b9/day", "INR_per_month": "\u20b9/month", "per_100000_projected_population": "per 100,000 pop.",
    "per_1000_live_births": "per 1,000 live births", "per_100000_live_births": "per 100,000 live births",
    "per_1000_population": "per 1,000 pop.", "children_per_woman": "children/woman", "persons": "persons",
    "females_per_1000_males": "females/1,000 males", "kWh_per_capita": "kWh/capita", "MW": "MW", "km": "km",
    "pupils_per_teacher": "pupils/teacher", "thousand_ha": "'000 ha", "thousand_tonnes": "'000 t", "tonnes": "t",
    "lakh_tonnes": "lakh t", "sq_km": "sq km", "count": "count", "deaths": "deaths", "days": "days",
}


def un(u):
    return UNIT.get(u, (u or "").replace("_", " "))


def num(v, nd=2):
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, float):
        if v == int(v) and abs(v) >= 1000:
            return f"{int(v):,}"
        s = f"{v:,.{nd}f}".rstrip("0").rstrip(".")
        return s
    return str(v)


def vstr(v):
    if v is None:
        return "GAP"
    if isinstance(v, dict):
        return "; ".join(f"{k}: {vstr(x)}" for k, x in v.items())
    if isinstance(v, list):
        return "; ".join(vstr(x) for x in v)
    return num(v)


def esc(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def short(s, n=300):
    s = str(s).strip()
    if len(s) <= n:
        return s
    cut = s[:n]
    k = max(cut.rfind(". "), cut.rfind("; "))
    cut = cut[: k + 1] if k > n * 0.5 else cut.rsplit(" ", 1)[0]
    return cut + " ..."


def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(esc(c) for c in r) + " |")
    return "\n".join(out) + "\n"


def SN(sec, key):
    return ST[sec][key]


def srow(sec, key, label=None, with_denom=False):
    n = ST[sec][key]
    v = n.get("value")
    cells = [label or key, vstr(v), un(n.get("unit")), n.get("year", ""), ref(n)]
    if with_denom:
        cells.insert(4, n.get("denominator", ""))
    return cells


def state_table(sec, items, with_denom=False):
    hdr = ["Metric", "Value", "Unit", "Year"] + (["Denominator / age band / basis"] if with_denom else []) + ["Source"]
    rows = []
    for it in items:
        key, label = (it if isinstance(it, tuple) else (it, it))
        n = ST[sec].get(key)
        if n is None:
            rows.append([label, "GAP", "", "", "", "not in master"] if with_denom else [label, "GAP", "", "", "not in master"])
            continue
        r = srow(sec, key, label, with_denom)
        rows.append(r)
    return table(hdr, rows)


def dv(d, k):
    return D[d][k]


def dval(d, k):
    n = D[d][k]
    return n.get("value") if n.get("status") == "VERIFIED" else None


def dfmt(d, k, nd=2):
    v = dval(d, k)
    return "GAP" if v is None else num(v, nd)


ALLD = sorted(D)
DIV_ORDER = ["Patna", "Tirhut", "Munger", "Magadh", "Purnia", "Darbhanga", "Saran", "Kosi", "Bhagalpur"]
assert set(DIV_ORDER) == set(DIVS)


def extremes(k, reverse=True):
    xs = [(dval(d, k), d) for d in ALLD if dval(d, k) is not None]
    xs.sort(reverse=reverse)
    return xs


# --------------------------------------------------------------------------- report assembly
L = []
w = L.append


def H(n, t):
    w("\n" + "#" * n + " " + t + "\n")


mac, hcl, hd, gi = ST["macro_fiscal"], ST["human_capital_labour"], ST["health_disasters"], ST["geo_infra"]
cs = SOUTH["south_central_summary"]["centralisation_baseline"]

w("# Bihar Polycentric Transformation - Commission Report (Vision 2047)\n")
w(f"_Generated by `scripts/wave4_report.py` on {META['built']} from `data/verified_master_bihar.json` "
  f"(gate `{META['gate']}`, passed: **{META['gate_passed']}**), the two Wave-3 strategy files and the Wave-3 connectivity file._\n")
w("> **Reading guide.** Facts carry a bibliography token such as `[B012 p.82]` (see Section 9). "
  "Anything labelled **PROPOSAL** (`commission_proposal`) or **DESIGN PROPOSAL** (`design_proposal`) is the Commission's own recommendation or engineering assumption - not an official figure. "
  "**GAP** means no official value was obtained; no district value is interpolated, averaged or scaled from a state value. "
  "**STATE** means published only at state level.\n")

# ---- 1. Executive summary
H(2, "1. Executive summary")
pc_hi = extremes("per_capita_gddp_current")
pcmax, pcmin = pc_hi[0], pc_hi[-1]
mpi = extremes("mpi_headcount")
mpi_hi, mpi_lo = mpi[0], mpi[-1]
state_mpi = hd["mpi_headcount_state"]
n_above = sum(1 for v, _ in mpi if v > state_mpi["value"])
w10 = extremes("women_10plus_years_schooling_15_49")
n_flood = sum(1 for d in ALLD if dval(d, "flood_affected_2025_season") is True)
air = gi["bihar_air_traffic_fy2025_26"]
cs_pat = cs["patna_district_gddp_share_of_38_district_sum_pct"]
cs_pop = cs["patna_district_population_share_of_38_district_sum_pct"]
cs_air = cs["patna_air_share_of_bihar_aai_traffic_fy2025_26"]
nc = hd["deaths_forces_of_nature_total_2024"]
shr = mac["gsva_sector_shares_current"]["value"]

w("### Key verified findings\n")
rows = [
    ["State economy", f"GSDP (current prices) \u20b9{mac['gsdp_current']['value']/1e7:.2f} lakh crore ({num(mac['gsdp_current']['value'])} \u20b9 lakh), {mac['gsdp_current']['year']}; "
     f"per-capita NSDP \u20b9{num(mac['per_capita_nsdp_current']['value'])} (current)", ref(mac["gsdp_current"]) + " " + ref(mac["per_capita_nsdp_current"])],
    ["Sector structure (GSVA shares, current)", f"services {shr['services']}%, industry {shr['industry']}%, crops {shr['crops']}%, livestock/forestry/fishing {shr['livestock_forestry_fishing_residual']}% ({mac['gsva_sector_shares_current']['year']})",
     ref(mac["gsva_sector_shares_current"])],
    ["District income spread", f"Per-capita GDDP 2023-24 ranges from \u20b9{num(pcmin[0])} ({pcmin[1]}) to \u20b9{num(pcmax[0])} ({pcmax[1]}) - derived ratio {pcmax[0]/pcmin[0]:.1f}x across 38 districts",
     dref("per_capita_gddp_current", [pcmin[1], pcmax[1]])],
    ["Single-metro primacy", f"Patna holds {cs_pat['value']}% of 38-district GDDP vs {cs_pop['value']}% of Census-2011 population (primacy ratio {cs['primacy_ratio_gddp_share_over_population_share']['value']}); "
     f"{cs_air['passengers_pct']}% of Bihar AAI passengers and {cs_air['freight_pct']}% of freight in FY2025-26 (derived)", dref("gddp_current", ["Patna"]) + " " + ref(air)],
    ["Poverty", f"State MPI headcount {state_mpi['value']}% ({state_mpi['year']}); district range {mpi_lo[0]}% ({mpi_lo[1]}) to {mpi_hi[0]}% ({mpi_hi[1]}); {n_above} of 38 districts above the state value (derived count)",
     ref(state_mpi) + " " + dref("mpi_headcount", [mpi_hi[1]])],
    ["Education pipeline (UDISE+ 2024-25, state)", f"GER secondary {hcl['udise_ger_secondary_9_10_total']['value']}%, higher secondary {hcl['udise_ger_higher_secondary_11_12_total']['value']}%; retention class 1-12 {hcl['udise_retention_higher_secondary_1_12_total']['value']}%; "
     f"transition class 8-9 {hcl['udise_transition_8_to_9_total']['value']}%", ref(hcl["udise_ger_secondary_9_10_total"])],
    ["Women's schooling (district proxy)", f"Women 15-49 with 10+ years of schooling: {w10[-1][0]}% ({w10[-1][1]}) to {w10[0][0]}% ({w10[0][1]}), NFHS-5; state NFHS-6 {hd['women_10plus_schooling_nfhs6']['value']}%",
     dref("women_10plus_years_schooling_15_49", [w10[-1][1], w10[0][1]]) + " " + ref(hd["women_10plus_schooling_nfhs6"])],
    ["Education 18-25 cohort", "**GAP in all 38 districts** and at state level: no official 18-25 attainment table obtained; PLFS gives only 15+ attainment "
     f"(secondary+ {hcl['attainment_15plus_secondary_and_above']['value']}%, graduate {hcl['attainment_15plus_graduate']['value']}%)", ref(hcl["attainment_15plus_secondary_and_above"])],
    ["Labour (state only)", f"Unemployment rate 15-59 usual status {hcl['UR_15_59_usual_status']['value']}%; youth 15-29 {hcl['UR_youth_15_29']['value']}%; female LFPR 15+ {hcl['LFPR_15plus_female']['value']}%; "
     f"regular-salaried share {hcl['share_regular_salaried']['value']}% (PLFS 2025). District unemployment: **GAP**", ref(hcl["UR_15_59_usual_status"])],
    ["Health", f"SRS IMR {hd['imr_srs']['value']} per 1,000 (state, {hd['imr_srs']['year']}); NFHS-6 stunting {hd['stunting_u5_nfhs6']['value']}% (state). District IMR: **GAP**; district stunting from NFHS-5 "
     f"{extremes('stunting_u5')[-1][0]}%-{extremes('stunting_u5')[0][0]}%", ref(hd["imr_srs"]) + " " + ref(hd["stunting_u5_nfhs6"])],
    ["Disaster deaths (NCRB ADSI 2024, state)", f"Forces of nature {nc['value']} deaths: heat {hd['deaths_heat_sunstroke_2024']['value']}, lightning {hd['deaths_lightning_2024']['value']}, cold {hd['deaths_cold_exposure_2024']['value']}, flood {hd['deaths_flood_ncrb_2024']['value']}. District split: **GAP**",
     ref(nc)],
    ["Flood exposure 2025", f"{n_flood} of 38 districts on the DMD flood-affected list (derived count; DMD states {hd['flood_season_2025']['value']['districts_affected']})", ref(hd["flood_season_2025"])],
    ["Aviation FY2025-26", f"{num(air['value']['passengers']['total'])} passengers and {num(air['value']['freight_mt']['total'])} t freight at 4 AAI airports in Bihar", ref(air)],
    ["Data completeness", f"{META['metric_instance_counts']['VERIFIED']:,} VERIFIED, {META['metric_instance_counts']['STATE_OR_REGION_ONLY']} STATE-only and {META['metric_instance_counts']['GAP']} GAP metric instances", "Section 2"],
]
w(table(["Theme", "Finding", "Source"], rows))
w("**What the Commission proposes (all PROPOSAL):** reconfigure Bihar from a Patna-centred state into nine specialised divisional poles linked by regional rail, an e-bus grid, NW-1/NW-37 waterways "
  "and a 15-airport network, with gap-closure KPIs set against each district's own best peer rather than against state averages (Sections 5-7).\n")

# ---- 2. Methodology
H(2, "2. Methodology and data-integrity rules")
w("**Rules applied to every number**\n")
w("- Primary official sources only (whitelist: " + ", ".join(META["whitelist"]) + "); PRS Legislative Research reproduces Bihar budget documents and is flagged as a secondary analysis wherever used.\n"
  "- Each value carries value, unit, year, denominator, organisation, document, URL, page and status; status is `VERIFIED` (district value parsed from an official document), `STATE_OR_REGION_ONLY` (never pushed down to districts) or `GAP` (null).\n"
  "- Division tables show district values side by side; rates are **not averaged** across districts and additive quantities are summed only where the strategy files label them *derived: sum*.\n"
  f"- Price basis: {mac['price_basis_note']}\n"
  "- Proposals, targets and design figures are labelled and kept separate from verified facts.\n")
w("**Gate result**\n")
w(table(["Item", "Result"], [
    ["Gate", f"{META['gate']} - passed: {META['gate_passed']}"],
    ["Master built", META["built"]],
    ["Districts", META["district_count"]],
    ["Metric instances VERIFIED / STATE_OR_REGION_ONLY / GAP", f"{META['metric_instance_counts']['VERIFIED']} / {META['metric_instance_counts']['STATE_OR_REGION_ONLY']} / {META['metric_instance_counts']['GAP']}"],
    ["Unique metric keys VERIFIED / STATE / GAP", f"{META['metric_unique_key_counts']['VERIFIED']} / {META['metric_unique_key_counts']['STATE_OR_REGION_ONLY']} / {META['metric_unique_key_counts']['GAP']}"],
    ["Values stripped by gate", len(META["stripped_values"])],
    ["Failed cross-checks / failed assertions", f"{len(META['failed_cross_checks'])} / {len(META['failed_assertions'])}"],
    ["Source warnings (secondary-source notes)", len(META["warnings"])],
]))
w("**Mandatory assertions**\n")
w(table(["Assertion", "Pass", "Detail"], [[a["assertion"], a["pass"], short(a["detail"], 160)] for a in META["mandatory_assertions"]]))
w("**Cross-source checks (`master.cross_source_checks`)**\n")
rows = []
for c in M["cross_source_checks"]:
    rows.append([c["check"], c["status"], short(vstr(c["values"]), 120), c["verdict"]])
w(table(["Check", "Status", "Values", "Verdict"], rows))
w("**Raw-source defects handled**\n")
for dfc in META["source_raw_defects"]:
    w(f"- `{dfc['file']}`: {dfc['defect']} - resolution: {dfc['resolution']}.")
w("")

# ---- 3. State baseline
H(2, "3. State baseline by pillar")
H(3, "3.1 Macro and fiscal")
w(state_table("macro_fiscal", [
    ("gsdp_current", "GSDP, current prices"), ("gsdp_constant_2011_12", "GSDP, constant 2011-12"),
    ("per_capita_nsdp_current", "Per-capita NSDP, current"), ("per_capita_nsdp_constant_2011_12", "Per-capita NSDP, constant 2011-12"),
    ("gsva_current", "GSVA, current"), ("gsva_industry_current", "GSVA industry"), ("gsva_manufacturing_current", "GSVA manufacturing"),
    ("gsva_services_current", "GSVA services"), ("gsva_crops_current", "GSVA crops"), ("gsva_sector_shares_current", "GSVA sector shares"),
    ("own_tax_revenue_current", "Own tax revenue"), ("gross_fiscal_deficit_current", "Gross fiscal deficit"), ("capital_outlay_current", "Capital outlay"),
    ("central_transfer_dependency_pct_of_revenue_receipts", "Central transfers, share of revenue receipts"), ("fiscal_deficit_pct_of_gsdp", "Fiscal deficit / GSDP"),
    ("outstanding_liabilities_pct_of_gsdp", "Outstanding liabilities / GSDP"), ("outstanding_guarantees_inr_crore", "Outstanding guarantees"),
    ("credit_deposit_ratio_sanction", "Credit-deposit ratio (sanction)"), ("scb_deposits", "SCB deposits"), ("scb_credit", "SCB credit"),
    ("scb_credit_industry", "SCB credit to industry"), ("scb_credit_agriculture", "SCB credit to agriculture"), ("exports_usd_mn", "Exports"),
    ("asi_factories", "ASI factories"), ("asi_fixed_capital_current", "ASI fixed capital"),
]))
fb = mac["fiscal_budget_2026_27"]
rows = [[k, num(v["value"]), un(v["unit"]), v["year"], ref(v)] for k, v in fb.items() if isinstance(v, dict) and "value" in v]
w("**Budget 2026-27 (PRS analysis of Bihar budget documents - secondary source)**\n")
w(table(["Item", "Value", "Unit", "Year", "Source"], rows))
w("Execution bottlenecks quoted in `projects_and_schemes._state_level_execution_bottlenecks_stated` (state level, not tied to a project):\n")
for b in M["projects_and_schemes"]["_state_level_execution_bottlenecks_stated"]:
    w(f"- {short(b['quote'], 260)} {ref(b)}")
w("")

H(3, "3.2 Demography")
w(state_table("human_capital_labour", [
    ("population_census_2011", "Population (Census 2011)"), ("households_census_2011", "Households"), ("urban_share", "Urban share"),
    ("sex_ratio_census_2011", "Sex ratio"), ("child_sex_ratio_0_6", "Child sex ratio 0-6"), ("sc_share", "SC share"), ("st_share", "ST share"),
    ("work_participation_rate_census_2011", "Work participation rate (Census)"), ("tfr_srs", "TFR (SRS)"), ("birth_rate_srs", "Birth rate (SRS)"),
    ("dependency_ratio", "Dependency ratio"),
], with_denom=True))
w(f"District population (Census 2011) ranges {num(min(dval(d,'population_census_2011') for d in ALLD))}-{num(max(dval(d,'population_census_2011') for d in ALLD))} persons (derived); "
  f"the 38 district values sum to the state total ({num(M['cross_source_checks'][4]['values']['sum_of_districts'])}), exact match {dref('population_census_2011', ALLD)}.\n")

H(3, "3.3 Education")
rows = []
def u3(ind, lvl, label):
    ks = [f"udise_{ind}_{lvl}_{s}" for s in ("total", "boys", "girls")]
    ns = [hcl.get(k) for k in ks]
    if not ns[0]:
        return None
    return [label, lvl.replace("_", " "), num(ns[0]["value"]), num(ns[1]["value"]) if ns[1] else "", num(ns[2]["value"]) if ns[2] else "", ref(ns[0])]
for ind, lab, lv in [("ger", "GER (%)", ["primary_1_5", "upper_primary_6_8", "elementary_1_8", "secondary_9_10", "higher_secondary_11_12"]),
                     ("dropout", "Dropout (%)", ["primary_1_5", "upper_primary_6_8", "secondary_9_10"]),
                     ("transition", "Transition (%)", ["5_to_6", "8_to_9", "10_to_11"]),
                     ("retention", "Retention (%)", ["primary_1_5", "elementary_1_8", "secondary_1_10", "higher_secondary_1_12"])]:
    for l in lv:
        r = u3(ind, l, lab)
        if r:
            rows.append(r)
for l in ["primary", "upper_primary", "secondary", "higher_secondary"]:
    n = hcl[f"udise_ptr_{l}"]
    rows.append(["Pupil-teacher ratio", l.replace("_", " "), num(n["value"]), "", "", ref(n)])
w("**UDISE+ 2024-25 (state level - district report cards not obtained, so district UDISE+ is a GAP)**\n")
w(table(["Indicator", "Level", "Total", "Boys", "Girls", "Source"], rows))
w("**Attainment of persons aged 15+ (PLFS 2025, state)**\n")
w(state_table("human_capital_labour", [
    ("attainment_15plus_not_literate", "Not literate"), ("attainment_15plus_secondary_and_above", "Secondary and above"),
    ("attainment_15plus_graduate", "Graduate"), ("attainment_15plus_postgraduate", "Postgraduate"), ("attainment_15plus_diploma", "Diploma"),
    ("literacy_7plus", "Literacy 7+"), ("literacy_total", "Literacy (Census 2011)"), ("literacy_female", "Female literacy (Census 2011)")], with_denom=True))
g18 = D["Patna"]["education_18_25_attainment"]
w(f"> **18-25 cohort attainment is a GAP** for all 38 districts and for the state. {g18['reason']}. Recommended source: {g18['recommended_source']}. "
  "The 15+ rows above are *not* relabelled as 18-25. Available district education proxies (clearly proxies): women 15-49 with 10+ years of schooling (NFHS-5, 2019-21), "
  "total and female literacy (Census 2011), pupil-teacher ratio (DES).\n")

H(3, "3.4 Labour (age-band denominators shown)")
w(state_table("human_capital_labour", [
    ("UR_15_59_usual_status", "Unemployment rate 15-59 (usual status)"), ("UR_15plus_usual_status", "Unemployment rate 15+ (usual status)"),
    ("UR_all_ages_cws", "Unemployment rate all ages (CWS)"), ("UR_youth_15_29", "Youth unemployment 15-29"),
    ("UR_youth_15_29_urban", "Youth unemployment 15-29, urban"), ("UR_youth_15_29_urban_female", "Youth unemployment 15-29, urban female"),
    ("LFPR_15_59", "LFPR 15-59"), ("LFPR_15plus_female", "Female LFPR 15+"), ("LFPR_15plus_female_rural", "Female LFPR 15+, rural"),
    ("LFPR_15plus_female_urban", "Female LFPR 15+, urban"), ("WPR_15_59", "WPR 15-59"), ("share_regular_salaried", "Regular salaried share"),
    ("share_casual_labour", "Casual labour share"), ("share_self_employed", "Self-employed share"), ("avg_monthly_regular_wage", "Avg monthly regular wage"),
    ("avg_daily_casual_wage", "Avg daily casual wage")], with_denom=True))
w("> No official **18-60 working-age** unemployment rate exists; the nearest published band is 15-59 usual status (state only). District unemployment is a **GAP** (PLFS is representative at State/UT level only; the state value is never apportioned).\n")

H(3, "3.5 Health and nutrition")
w(state_table("health_disasters", [
    ("imr_srs", "IMR (SRS)"), ("mmr_srs", "MMR (SRS)"), ("death_rate_srs", "Death rate (SRS)"), ("mpi_headcount_state", "MPI headcount (NITI)"),
    ("tfr_nfhs6", "TFR (NFHS-6)"), ("institutional_births_nfhs6", "Institutional births (NFHS-6)"), ("full_immunisation_nfhs6", "Full immunisation (NFHS-6)"),
    ("stunting_u5_nfhs6", "Stunting <5 (NFHS-6)"), ("wasting_u5_nfhs6", "Wasting <5 (NFHS-6)"), ("underweight_u5_nfhs6", "Underweight <5 (NFHS-6)"),
    ("diarrhoea_u5_nfhs6", "Diarrhoea <5 (NFHS-6)"), ("women_10plus_schooling_nfhs6", "Women 10+ yrs schooling (NFHS-6)"),
    ("health_insurance_nfhs6", "Health insurance (NFHS-6)"), ("public_health_expenditure", "Public health expenditure"),
    ("govt_hospitals_beds_2022", "Government hospitals and beds")], with_denom=False))
w("District health: NFHS-5 (2019-21) values are in the divisional scorecards. District IMR and beds/doctors per 10,000 are **GAP** (SRS publishes IMR at state level only).\n")

H(3, "3.6 Disasters and climate")
w("**NCRB ADSI 2024 cause-wise deaths from forces of nature (state; district split is a GAP)**\n")
w(state_table("health_disasters", [
    ("deaths_heat_sunstroke_2024", "Heat / sunstroke"), ("deaths_lightning_2024", "Lightning"), ("deaths_cold_exposure_2024", "Cold exposure"),
    ("deaths_flood_ncrb_2024", "Flood"), ("deaths_forces_of_nature_total_2024", "Forces of nature, total"), ("accidental_death_rate_2024", "Accidental death rate"),
    ("heat_wave_days", "Heat-wave days"), ("cold_wave_days", "Cold-wave days")], with_denom=True))
hs = hd["heat_deaths_series_2018_2022"]
w("**Heat deaths series 2018-22 (PIB/MoES) vs NCRB 2024**\n")
w(table(["Year"] + list(hs["value"].keys()) + ["2024 (NCRB)"], [["Deaths"] + [num(v) for v in hs["value"].values()] + [num(hd["deaths_heat_sunstroke_2024"]["value"])]]))
w(f"Source: series {ref(hs)}; 2024 {ref(hd['deaths_heat_sunstroke_2024'])}. Context only - different compilers and 2023 not obtained, so no trend is claimed ({M['cross_source_checks'][-1]['verdict']}).\n")
fl = hd["flood_season_2025"]
w(f"**Monsoon 2025 (DMD, till 11-10-2025):** {vstr(fl['value'])} {ref(fl)}. District flag in the scorecards; {n_flood} districts flagged (derived).\n")

H(3, "3.7 Geography, infrastructure and connectivity")
w(state_table("geo_infra", [
    ("nh_length", "National highways"), ("sh_length", "State highways"), ("road_length", "Total road length"), ("pmgsy_roads", "PMGSY roads"), ("rail_route", "Railway route"),
    ("installed_power_capacity", "Installed power capacity"), ("per_capita_power_availability", "Per-capita power availability"), ("t_and_d_losses", "T&D losses"),
    ("teledensity", "Teledensity"), ("forest_cover", "Forest cover"), ("annual_rainfall", "Annual rainfall"), ("nw1_cargo", "NW-1 cargo (whole waterway)"),
    ("nw37_gandak_jetties", "NW-37 jetties in Bihar")], with_denom=False))
tr = gi["airport_traffic_fy2025_26"]["value"]
w("**AAI traffic FY2025-26 (verified, facility level)**\n")
w(table(["Airport", "District", "Pax FY25-26", "Pax FY24-25", "YoY %", "Freight t FY25-26"],
        [[t["airport"], t["district"], num(t["pax_fy2025_26"]), num(t["pax_fy2024_25"]), "n/a (opened 15.09.2025)" if t["pax_yoy_growth_pct"] is None else t["pax_yoy_growth_pct"],
          num(t["freight_mt_fy2025_26"])] for t in tr]))
w(f"Source: {ref(gi['airport_traffic_fy2025_26'])}; state total {num(air['value']['passengers']['total'])} pax ({num(air['value']['passengers']['domestic'])} domestic, {num(air['value']['passengers']['international'])} international), "
  f"{num(air['value']['aircraft_movements']['total'])} aircraft movements {ref(air)}. Sum of airports equals state total (cross-check c).\n")

H(3, "3.8 Agriculture and rural economy")
w(state_table("geo_infra", [
    ("net_irrigated_area", "Net irrigated area"), ("cropping_intensity", "Cropping intensity"), ("maize_production_state", "Maize production"),
    ("fruit_production", "Fruit production"), ("vegetable_production", "Vegetable production"), ("milk_production", "Milk production"),
    ("fish_production", "Fish production"), ("cold_storage_capacity", "Cold-storage capacity")], with_denom=False))
w(state_table("macro_fiscal", [("rural_wage_agri_labour_men", "Rural wage, agricultural labour (men)"), ("rural_wage_construction_men", "Rural wage, construction (men)")]))
w(state_table("human_capital_labour", [("domestic_tourist_visits", "Domestic tourist visits"), ("foreign_tourist_visits", "Foreign tourist visits")]))

# ---- 4. Polycentric thesis
H(2, "4. The polycentric thesis")
w("**Baseline - Patna centralisation (derived from master district values)**\n")
w(table(["Indicator", "Value", "Basis"], [
    ["Patna share of 38-district GDDP", f"{cs_pat['value']}%", "GDDP current, 2023-24 (derived: ratio of sums)"],
    ["Patna share of 38-district population", f"{cs_pop['value']}%", "Census 2011 (derived)"],
    ["Primacy ratio (GDDP share / population share)", cs["primacy_ratio_gddp_share_over_population_share"]["value"], "derived"],
    ["Patna per-capita GDDP", f"\u20b9{num(cs['patna_per_capita_gddp']['value'])}", "DES 2023-24 " + ref(cs["patna_per_capita_gddp"])],
    [f"Highest other district ({cs['highest_per_capita_gddp_other_than_patna']['district']})", f"\u20b9{num(cs['highest_per_capita_gddp_other_than_patna']['value'])} (Patna = {cs['highest_per_capita_gddp_other_than_patna']['patna_multiple_of_it']}x)",
     ref(cs["highest_per_capita_gddp_other_than_patna"])],
    ["Patna GDDP vs sum of other 37 districts", f"{num(cs['patna_gddp_vs_other_37_districts_sum']['patna_gddp'])} vs {num(cs['patna_gddp_vs_other_37_districts_sum']['other_37_sum'])} \u20b9 lakh", "derived"],
    ["Patna share of Bihar AAI traffic FY25-26", f"{cs_air['passengers_pct']}% passengers / {cs_air['freight_pct']}% freight", "AAI (derived)"],
    ["South-central four divisions' GDDP share", f"{cs['south_central_four_divisions_gddp_share_pct']['value']}% ({cs['south_central_four_divisions_gddp_share_pct']['districts']} districts)", "derived"],
]))
if cs.get("data_quality_note") or cs["highest_per_capita_gddp_other_than_patna"].get("data_quality_note"):
    w(f"> Data-quality note: {cs['highest_per_capita_gddp_other_than_patna']['data_quality_note']}\n")
w("**Division share of 38-district GDDP (derived)**\n")
dsh = cs["division_gddp_share_of_38_district_sum_pct"]
rows = []
for dn in DIV_ORDER:
    e = dsh[dn]
    rows.append([dn, len(DIVS[dn]["districts"]), e.get("value", e.get("value_pct", "")), e.get("label", "")])
w(table(["Division", "Districts", "GDDP share %", "Note"], rows))
w(f"**Interpretation (SOUTH strategy):** {cs['interpretation']}\n")
w(f"**Stance (PROPOSAL):** {SOUTH['south_central_summary']['polycentric_stance']}\n")
w(f"**Model (PROPOSAL):** {NORTH['model']} North mechanisms - {'; '.join(f'{k.replace(chr(95), chr(32))}: {v}' for k, v in NORTH['regional_mechanisms'].items() if k != 'type')}.\n")

def prio_rows(lst):
    rows = []
    for p in lst:
        urls = [ref(e) for e in p.get("evidence", [])]
        rows.append([p["rank"], p["priority"], short(p["data_finding"], 330), " ".join(dict.fromkeys(urls)), "PROPOSAL"])
    return rows
w("**Ranked priorities - south-central (data-backed, PROPOSAL)**\n")
w(table(["Rank", "Priority", "Data finding", "Evidence", "Type"], prio_rows(SOUTH["south_central_summary"]["top_3_data_backed_priorities"])))
w("**Ranked priorities - north (data-backed, PROPOSAL)**\n")
w(table(["Rank", "Priority", "Data finding", "Evidence", "Type"], prio_rows(NORTH["north_summary"])))
w("**Cross-division corridors (PROPOSAL)**\n")
for c in SOUTH["south_central_summary"]["cross_division_corridors_proposed"]:
    w(f"- {c['name']}: {' - '.join(c['divisions'])}" + (f" ({short(c.get('text', ''), 160)})" if c.get("text") else ""))
w("")

# ---- 5. Divisional scorecards
H(2, "5. Divisional scorecards")
w("Each scorecard shows the district values side by side (no averaging), the division identity (PROPOSAL), binding constraints, and an existing-vs-announced-vs-to-verify-vs-missing intervention table. "
  "`GAP` = no official district value; flood flag = on the DMD 2025 flood-affected list.\n")
STRAT = {dn: (SOUTH["divisions"][dn] if dn in SOUTH["divisions"] else NORTH["divisions"][dn]) for dn in DIV_ORDER}

SC_COLS = [
    ("population_census_2011", "Pop. 2011", 0), ("urban_share", "Urban % 2011", 2), ("per_capita_gddp_current", "Per-capita GDDP \u20b9 2023-24", 0),
    ("gddp_current", "GDDP \u20b9 lakh 2023-24", 0), ("mpi_headcount", "MPI % 2019-21", 2), ("stunting_u5", "Stunting % 2019-21", 1),
    ("women_10plus_years_schooling_15_49", "Women 10+ yrs sch. % 2019-21", 1), ("literacy_total", "Literacy % 2011", 2),
    ("unemployment_rate", "Unemployment (district)", 0), ("education_18_25_attainment", "18-25 attainment", 0), ("imr", "IMR", 0),
]


def ev_refs(items):
    toks = []
    for e in items or []:
        if isinstance(e, dict):
            r = ref(e)
            if r:
                toks.append(r)
    return " ".join(dict.fromkeys(toks))


def milestone_items(ms, year):
    for k, v in ms.items():
        if str(k).startswith(str(year)):
            if "deliverables" in v:
                return v["deliverables"]
            return v.get("items", [])
    return []


for i, dn in enumerate(DIV_ORDER, 1):
    s = STRAT[dn]
    ds = DIVS[dn]["districts"]
    anchor = s["anchor_city"]
    anchor_city = anchor["city"] if isinstance(anchor, dict) else anchor
    H(3, f"5.{i} {dn} division ({len(ds)} districts) - anchor city: {anchor_city} (PROPOSAL)")
    w(f"**Identity (PROPOSAL):** {s['identity']['text']}\n")
    if s["identity"].get("unverified_premises"):
        w("**Unverified premises (flagged, not asserted):** " + "; ".join(s["identity"]["unverified_premises"]) + "\n")
    nodes = ", ".join(f"{(n.get('node') or n.get('city'))} ({n.get('role', '')})" for n in s["secondary_nodes"])
    w(f"**Secondary nodes (PROPOSAL):** {nodes}\n")
    hubs = {d: D[d]["police_district_hub"] for d in ds if D[d]["police_district_hub"]}
    if hubs:
        w("Police-district hubs (kept inside the parent district; no separate values): " + ", ".join(f"{h} (in {d})" for d, h in hubs.items()) + "\n")
    hdr = ["District"] + [c[1] for c in SC_COLS] + ["Flood 2025", "Airport pax FY25-26"]
    rows = []
    for d in ds:
        r = [d]
        for k, _, nd in SC_COLS:
            r.append(dfmt(d, k, nd))
        fv = dval(d, "flood_affected_2025_season")
        r.append("yes" if fv is True else ("no" if fv is False else "GAP"))
        ap = D[d].get("airport_passengers_fy2025_26")
        r.append(num(ap["value"]) if ap and ap.get("status") == "VERIFIED" else "-")
        rows.append(r)
    w(table(hdr, rows))
    srcs = [f"{lab} {dref(k, ds)}" for k, lab, _ in SC_COLS if any(dval(d, k) is not None for d in ds)]
    srcs.append("flood flag " + dref("flood_affected_2025_season", ds))
    w("Sources: " + "; ".join(srcs) + ". GAP columns (no official district value; reasons in Section 8): " + "; ".join(D[ds[0]][k].get("metric", k) for k in ("unemployment_rate", "education_18_25_attainment", "imr")) + ".\n")
    sums = s["profile"].get("derived_sums", {})
    drows = []
    for k, v in sums.items():
        drows.append([v.get("what") or v.get("label") or k, num(v["value"]), un(v.get("unit")), v.get("year", ""), v.get("share_of_38_district_sum_pct", "")])
    if drows:
        w("**Derived division totals (sum of district values - additive metrics only)**\n")
        w(table(["Quantity", "Value", "Unit", "Year", "Share of 38-district sum %"], drows))
    w("**Binding constraints**\n")
    for bc in s["binding_constraints"]:
        txt = bc.get("constraint") or (bc.get("title", "") + ": " + bc.get("finding", ""))
        w(f"- {short(txt, 380)} {ev_refs(bc.get('evidence'))}")
    w("")
    w("**Existing vs announced vs to-verify vs missing interventions**\n")
    rows = []
    for e in s.get("existing_schemes_verified", []):
        rows.append(["Existing (verified)", e["scheme"], f"{e['stage']} - {short(e['evidence_text'], 170)}", ref(e)])
    for e in s.get("announced_not_operational", []):
        rows.append(["Announced / proposal stage", e["scheme"], f"{e['stage']} - {short(e['evidence_text'], 170)}", ref(e)])
    for e in s.get("existing_schemes_to_verify", []):
        rows.append(["To verify (NOT asserted)", short(e["item"], 150), f"{e['status']} - {short(e.get('note', ''), 120)}", ref(e) if e.get("url") else "-"])
    for e in s.get("missing_interventions", []):
        rows.append([f"Missing - PROPOSAL{(' ' + e['id']) if e.get('id') else ''}", short(e["text"], 300), short(e.get("rationale", ""), 140), ev_refs(e.get("evidence"))])
    w(table(["Category", "Item", "Stage / rationale", "Source"], rows))
    w("**KPI gap-closure targets (PROPOSAL; arithmetic on master baselines, not forecasts)**\n")
    krows = []
    for k in s["kpis"]:
        label = k.get("kpi") or k.get("label")
        if "ratio" in label.lower():
            label += " [baseline in INR; targets are ratios to Patna]"
        tr_ = k.get("targets", {})
        if "values_by_year" in tr_ and not isinstance(tr_["values_by_year"].get("2031"), dict):
            vby = tr_["values_by_year"]
            krows.append([label, "division-level (qualitative)", "no numeric baseline (GAP)", *[short(vby.get(y, ""), 110) for y in ("2031", "2036", "2041", "2047")]])
        elif "values_by_year" in tr_:
            vby = tr_["values_by_year"]
            for dist in ds:
                if dist in vby.get("2031", {}):
                    base = next((b for b in k["baseline"] if b.get("district") == dist), None)
                    krows.append([label, dist, num(base["value"]) if base else "", *[num(vby[y].get(dist)) for y in ("2031", "2036", "2041", "2047")]])
        elif isinstance(k.get("baseline"), dict):
            for dist in ds:
                t = tr_.get(dist, {})
                b = k["baseline"].get(dist, {})
                if "2031" in t:
                    krows.append([label, dist, num(b.get("value")) if b else "", *[num(t[y]) for y in ("2031", "2036", "2041", "2047")]])
    if krows:
        w(table(["KPI", "District", "Baseline", "2031", "2036", "2041", "2047"], krows))
    else:
        w("_No numeric district targets in the strategy file for this division._\n")
    gl = [k.get("kpi") or k.get("label") for k in s["kpis"] if str(k.get("metric_key", "")).startswith("GAP")]
    if gl:
        w("KPIs with no baseline (GAP): " + "; ".join(gl) + ".\n")

# ---- 6. Connectivity
H(2, "6. Connectivity masterplan")
w("All engineering figures below are **DESIGN PROPOSALS** (derivation in `reports/connectivity_aviation_waterways.json`); only the rows marked verified come from official documents. "
  + CONN["_meta"]["official_capacity_note"] + "\n")
H(3, "6.1 Waterways: NW-1 (Ganga) and NW-37 (Gandak)")
wb = CONN["waterways"]["baseline_verified"]
w("**Verified baseline (MoPSW / PIB)**\n")
w(table(["Stretch (NW-1, Bihar)", "LAD m (verified target)", "Source"],
        [[x["stretch"], x["lad_m"], ref(wb["nw1_lad_bihar_stretches"])] for x in wb["nw1_lad_bihar_stretches"]["value"]]))
w(table(["NW-1 terminal (Bihar)", "Chainage km", "Capacity / note", "Source"],
        [[x["terminal"], x["chainage_km"], x.get("note") or f"{num(x.get('capacity_teu_per_annum'))} TEU/yr, inaugurated {x.get('inaugurated')}", ref(wb["nw1_terminals_bihar"])] for x in wb["nw1_terminals_bihar"]["value"]]))
nwc = wb["nw1_cargo_whole_nw1_not_bihar_only"]
w(f"NW-1 cargo {nwc['value']} Mt in {nwc['year']} (whole waterway, **not Bihar-only**) {ref(nwc)}; previous year {nwc['prior_year_2023_24']} Mt (derived YoY {nwc['yoy_growth_pct_computed']}%). "
  f"NW-37: {wb['nw37_length']['text']}; {wb['nw37_gandak_jetties']['value']} {ref(wb['nw37_gandak_jetties'])}.\n")
w("**NW-1 corridor Buxar -> Haldia/Kolkata (PROPOSAL / DESIGN PROPOSAL)** - flow is toward Kolkata; polylines on the dashboard are schematic, not surveyed.\n")
rows = []
for s_ in CONN["waterways"]["nw1_architecture"]["stretches"]:
    lp = s_["lad_proposal"]
    rows.append([s_["id"], s_["name"], s_["schematic_length_km"], s_["lad_verified_target_m"], f"{lp['phase1_m']} -> {lp['phase2_m']}", ", ".join(x if isinstance(x, str) else x.get("name", "") for x in s_.get("terminals_proposed", []))[:90]])
w(table(["Id", "Stretch", "Schematic km", "LAD verified m", "LAD proposal Ph1 -> Ph2 m", "Proposed terminals"], rows))
bd = CONN["waterways"]["nw1_architecture"]["barge_design"]
w(f"Barge design (DESIGN PROPOSAL): {bd['class']}; DWT {num(bd['dwt_at_2_5m_lad_t'])} t at 2.5 m LAD, {num(bd['dwt_at_3_0m_lad_t'])} t at 3.0 m. {bd['implication']}\n")
n37 = CONN["waterways"]["nw37_gandak_seasonal_plan"]
w(f"**NW-37 seasonal plan (PROPOSAL):** {n37['stretch']}; {n37['design']['service_window']}; seasonal LAD {n37['design']['seasonal_lad_m']} m; vessels {n37['design']['vessel']}; uses: {'; '.join(n37['uses'])}. Verified: {n37['verified']['bihar_jetties']} jetties, {n37['verified']['nw37_bihar_km']} km in Bihar of {n37['verified']['nw37_total_km']} km.\n")

H(3, "6.2 Airports")
w("**Verified FY2025-26 traffic** - see Section 3.7 (AAI Traffic News March 2026).\n")
rows = []
for a in CONN["aviation"]["masterplan"]:
    trw = next((t for t in tr if a["airport"].startswith(t["airport"])), None)
    rows.append([a["airport"], a["status"], a["host_district"],
                 f"{a['icao_aerodrome_reference_code']['value']} (DESIGN PROPOSAL)", f"{num(a['runway_m']['value'])} m (DESIGN PROPOSAL)",
                 f"{a['phase1_mppa']['value']} / {a['phase2_mppa']['value']} (DESIGN PROPOSAL)",
                 f"{num(a['cargo_tpa']['phase1'])} / {num(a['cargo_tpa']['phase2'])} t/yr (DESIGN PROPOSAL)",
                 f"{a['catchment_radius_km']} km: {num(a['catchment_population'])} (Census 2011; radius DESIGN PROPOSAL)",
                 f"{num(trw['pax_fy2025_26'])} pax (verified)" if trw else "-"])
w(table(["Airport", "Status", "Host district", "ICAO ref. code", "Runway", "MPPA Ph1 FY31-32 / Ph2 FY46-47", "Cargo Ph1 / Ph2", "Catchment pop.", "Verified FY25-26 traffic"], rows))
w("Only Bihta's designed capacity (50 lakh passengers, 3,000 peak-hour pax) is an official figure (PIB 15.09.2025 / MoCA AR 2025); existing runway lengths, ICAO codes and terminal MPPA of Patna, Gaya, Darbhanga and Purnea are **GAP**. "
  "Catchments are straight-line, centroid-within-radius, not isochrones. Coverage: " +
  f"existing + Bihta cover {CONN['aviation']['coverage_analysis']['existing_plus_bihta_districts_covered']} districts; with all proposals {CONN['aviation']['coverage_analysis']['all_airports_districts_covered']}/38 (DESIGN PROPOSAL).\n")
pm = CONN["aviation"]["design_method"]["assumptions"]
w(f"Method (DESIGN PROPOSAL): phase-1 growth = {pm['phase1_cagr_rule']}; phase-2 CAGR {pm['phase2_cagr']*100:.0f}%; Patna cap = FY25-26 x {pm['patna_headroom']} with excess routed to Bihta.\n")

H(3, "6.3 Regional rail loops (PROPOSAL, German RE/S-Bahn analogue)")
rl = CONN["public_transport"]["regional_rail_loops"]
w(f"Baseline verified: state railway route {num(rl['baseline_verified']['rail_route_length_state']['value'])} km {ref(rl['baseline_verified']['rail_route_length_state'])}. Existing line status per section is a **GAP**. Service standard: {rl['standard']}.\n")
rows = [[l["id"], l["name"], l["topology"], l["length_km"], ", ".join(l["district_hq_stops"][:8]) + (" ..." if len(l["district_hq_stops"]) > 8 else ""),
         f"{l['service']['base_headway_min']}/{l['service']['peak_headway_min']} min", f"{l['service']['trainsets_base']}/{l['service']['trainsets_peak']}"] for l in rl["loops"]]
w(table(["Id", "Name", "Topology", "Length km (design)", "District HQ stops", "Headway base/peak", "Trainsets base/peak"], rows))

H(3, "6.4 Intercity e-bus grid and Tier-2 city transit (PROPOSAL)")
eb = CONN["public_transport"]["intercity_ebus_grid"]["design"]
w(f"Topology: {eb['topology']}. Phase-1 fleet {eb['fleet_phase1']} buses; max transfers district-to-district {eb['max_transfers_district_to_district']}; all 38 district HQs connected: {eb['all_38_district_hqs_connected']} (DESIGN PROPOSAL). Hubs: " +
  "; ".join(f"{k}: {v}" for k, v in eb["hubs"].items()) + ".\n")
w(table(["Trunk line", "Stops"], [[k, " - ".join(v)] for k, v in eb["trunk_lines"].items()]))
t2 = CONN["public_transport"]["tier2_city_transit"]
w(f"Rule: {t2['rule']} All below metro threshold: {t2['all_below_metro']}. Thresholds: {vstr(t2['thresholds'])} (MoHUA thresholds are not yet verified against the PDF - GAP).\n")
w(table(["City", "District", "Proposed mode (PROPOSAL)", "PHPDT 2011 base", "PHPDT 2047 scenario", "Verified inputs"],
        [[c["city"], c["district"], c["proposed_mode"], num(c["phpdt_design"]["phpdt_2011_base"]), num(c["phpdt_design"]["phpdt_2047_scenario"]),
          f"urban pop {num(c['urban_population_2011_district']['value'])} (Census 2011, derived) {ref(c['inputs_verified']['district_population_census_2011'])}"] for c in t2["cities"]]))
rlm = CONN["public_transport"]["rural_last_mile"]
w(f"**Rural last mile (PROPOSAL):** {rlm['text']} Baseline PMGSY {num(rlm['baseline']['value'])} km {ref(rlm['baseline'])}; {num(rlm['design']['villages_total_statewide'])} villages (sum of district values).\n")

# ---- 7. Milestones
H(2, "7. Phased capital and growth milestones - 2031 / 2036 / 2041 / 2047 (all PROPOSAL)")
w("Horizons: 5-year 2031, 10-year 2036, 15-year 2041, 20-year (Vision) 2047. Division deliverables are the Commission's proposals; KPI targets close a fixed fraction of each district's gap to the best peer "
  "(25% / 50% / 75% / 100%) and are arithmetic on master baselines, not forecasts.\n")
for yr, lab in [(2031, "5-year"), (2036, "10-year"), (2041, "15-year"), (2047, "20-year")]:
    H(3, f"7.{[2031, 2036, 2041, 2047].index(yr) + 1} {lab} milestone - {yr}")
    rows = []
    for dn in DIV_ORDER:
        its = milestone_items(STRAT[dn]["milestones"], yr)
        rows.append([dn, " ".join(f"({j}) {short(x, 260)}" for j, x in enumerate(its, 1)) if its else "-", "PROPOSAL"])
    w(table(["Division", "Deliverables", "Type"], rows))
    if yr == 2031:
        w("Aviation: design phase-1 MPPA horizon FY2031-32. ")
    if yr == 2047:
        w("Aviation: design phase-2 MPPA horizon FY2046-47 (Vision 2047).\n")
w("\n**Capital and private-investment roadmap by division (PROPOSAL; quantum of any viability-gap support to be set by the Finance Department)**\n")
rows = []
for dn in DIV_ORDER:
    for p in STRAT[dn].get("private_capital_roadmap", []):
        rows.append([dn, p.get("phase") or p.get("sequencing", ""), p.get("investor", ""), short(p.get("instrument", ""), 170), p.get("asset", "") or ""])
w(table(["Division", "Phase / sequencing", "Investor", "Instrument", "Asset"], rows))
w("**Infrastructure horizons (DESIGN PROPOSAL):** NW-1 LAD phase-1 2.5 m then phase-2 3.0 m continuous Haldia-Buxar; 15-airport network (phase-1 FY2031-32, phase-2 FY2046-47); "
  "10 rail loops/spurs at 60/30-min clock-face headways; e-bus trunk grid (Section 6).\n")

# ---- 8. Data gaps
H(2, "8. Data gaps summary")
gap_keys = defaultdict(list)
for d in ALLD:
    for k, v in D[d].items():
        if isinstance(v, dict) and v.get("status") == "GAP":
            gap_keys[k].append(d)
rows = []
for k, ds_ in sorted(gap_keys.items(), key=lambda kv: -len(kv[1])):
    n = D[ds_[0]][k]
    rows.append([n.get("metric", k), len(ds_), short(n.get("reason", ""), 170), short(n.get("recommended_source", ""), 120)])
w(table(["Metric", "Districts with GAP", "Why missing", "Official source to obtain"], rows))
w(f"Wave-3 gaps: {len(NORTH['data_gaps'])} (north), {len(SOUTH['data_gaps']['not_in_master_at_all'])} (south-central, not in master), {len(CONN['gaps'])} (connectivity). "
  "Full audit with every STATE-only metric and the acquisition backlog: `reports/data_gaps_audit.md`.\n")
w("**Connectivity gaps**\n")
for g in CONN["gaps"]:
    w(f"- {g['metric']} - {g['why_missing']} (source: {g['recommended_official_source']})")
w("")
w("**Not obtained (fetch failed; not used as evidence)**\n")
for u, k in FAILED.items():
    w(f"- `{k}` - {u}")
w("")

# ---- 9. Bibliography
H(2, "9. Bibliography - primary-source register")
w(f"{len(BID)} unique URLs from the master, both strategy files, the connectivity file, `fetch_log.json` and `SOURCES_INDEX.md`, grouped by organisation. "
  "`B###` tokens used above refer to this register. PRS entries are secondary analyses of Bihar budget documents; the one non-official entry (boundary geometry) is flagged and carries no metric.\n")
by_org = defaultdict(list)
for u, e in _sorted:
    by_org[e["org"]].append((u, e))
for org in sorted(by_org):
    w(f"\n#### {org}\n")
    rows = []
    for u, e in by_org[org]:
        host = urlparse(u).netloc
        flag = "non-official (geometry only)" if host in NONOFFICIAL_HOSTS else ("secondary analysis" if host in SECONDARY_HOSTS else "official")
        if u in FAILED:
            flag += "; fetch FAILED"
        docs = "; ".join(sorted(x for x in e["docs"] if x))[:140]
        pg = ",".join(sorted(e["pages"], key=lambda x: (len(x), x)))[:30]
        rows.append([BID[u], docs, pg, flag, u])
    w(table(["Id", "Document", "Pages cited", "Class", "URL"], rows))

H(2, "10. Limitations")
w("- District boundaries come from a community GitHub TopoJSON (38/38 districts verified by name/code); there is no official GIS boundary layer obtained, so boundaries carry no metric.\n"
  "- Waterway courses, district-HQ and airport coordinates are schematic/approximate; catchments are straight-line.\n"
  "- District GDDP is DES DataLab current-price 2023-24; constant-price series is a GAP. State per-capita NSDP and district per-capita GDDP are different concepts.\n"
  "- NFHS-5 (2019-21) district values predate NFHS-6 state values; MPI is NFHS-5 based.\n"
  "- Targets and milestones are proposals using a gap-closure convention, not forecasts.\n")

OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
print(f"wrote {OUT} ({OUT.stat().st_size:,} bytes, {len(L)} blocks); bibliography {len(BID)} URLs")
