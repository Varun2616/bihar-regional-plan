#!/usr/bin/env python3
"""WAVE 1 — build the four citation-locked auditor datasets from data/raw_extracted/.

Outputs (each metric follows the citation-gatekeeper schema):
  data/macro_fiscal.json, data/human_capital_labour.json, data/health_disasters.json, data/geo_infra.json

Rules enforced here:
  * every value carries value/unit/year/denominator/source_org/document/url/page/status
  * district values only where the source itself publishes a district figure (never scaled from state)
  * state-only metrics carry status STATE_OR_REGION_ONLY + granularity
  * metrics that could not be sourced are emitted as GAP entries (value null) so Wave 2 can log them
Usage: .venv/bin/python -I scripts/wave1_build.py
"""
import json, re, pathlib, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw_extracted"
NAMES = json.loads((ROOT / "data/district_names.json").read_text())
DISTRICTS = NAMES["districts"]
D2DIV = {d: dv for dv, ds in NAMES["divisions"].items() for d in ds}
TODAY = datetime.date.today().isoformat()

# ---------------------------------------------------------------- sources
SRC = {
    "des": dict(source_org="Directorate of Economics & Statistics, Planning & Development Dept, Govt of Bihar",
                document="DES DataLab — district Economic Indicators (getDistrictDetails)", url="https://statedata.bihar.gov.in/dataLab/"),
    "nfhs5d": dict(source_org="IIPS / Ministry of Health & Family Welfare", document="NFHS-5 (2019-21) District Fact Sheet"),
    "niti": dict(source_org="NITI Aayog", document="National Multidimensional Poverty Index: A Progress Review 2023",
                 url="https://www.niti.gov.in/sites/default/files/2023-08/India-National-Multidimentional-Poverty-Index-2023.pdf"),
    "plfs": dict(source_org="MoSPI / National Statistics Office", document="PLFS Annual Report 2025 (Jan–Dec 2025), Appendix-A",
                 url="https://www.mospi.gov.in/uploads/publications_reports/publications_reports1780040415321_0624fb13-fb47-40bc-b470-7c7e9635c3ef_PLFS_2025_F_REV_29052026.pdf"),
    "rbi": dict(source_org="Reserve Bank of India", document="Handbook of Statistics on Indian States 2025-26",
                url="https://rbidocs.rbi.org.in/rdocs/Publications/PDFs/0HSIS30112026_FL51CD1464EA2843638B1C96BC30BE2889.PDF"),
    "nfhs6": dict(source_org="IIPS / Ministry of Health & Family Welfare", document="NFHS-6 (2023-24) Fact Sheets — Bihar",
                  url="https://www.nfhsiips.in/nfhsuser/assets/National%20Family%20Health%20Survey%20(NFHS-6)%202023-2024%20Fact%20Sheets.pdf"),
    "prs26": dict(source_org="PRS Legislative Research (analysis of Bihar Budget documents)", document="Bihar Budget Analysis 2026-27",
                  url="https://prsindia.org/files/budget/budget_state/bihar/2026/Budget_Analysis_2026-27-Bihar.pdf"),
    "prs25": dict(source_org="PRS Legislative Research (analysis of Bihar Budget documents)", document="Bihar Budget Analysis 2025-26",
                  url="https://prsindia.org/files/budget/budget_state/bihar/2025/Bihar_Budget_Analysis_2025-26.pdf"),
    "dmd": dict(source_org="Disaster Management Department, Govt of Bihar", document="Flood/Heavy Rainfall Report [As on 11-10-2025 at 06:00 PM]",
                url="https://betastate.bihar.gov.in/file_2/FileUpload/2025/Nov/17-Nov-2025/12/DyPage/03b6903b-5ff2-44e8-80bb-c5cbf632241a.pdf"),
    "mopsw": dict(source_org="Ministry of Ports, Shipping & Waterways", document="Statistics of Inland Water Transport 2024-25",
                  url="https://shipmin.gov.in/sites/default/files/Statistics%20of%20Inland%20Water%20Transport%202024-25.pdf"),
    "pib_ww": dict(source_org="Press Information Bureau (MoPSW)", document="PIB background document on inland waterways, Jul 2026",
                   url="https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/jul/doc2026729936101.pdf"),
    "pib_av": dict(source_org="Press Information Bureau (MoCA)", document="Bihar's Growing Wings of Air Connectivity (15 Sep 2025)",
                   url="https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/sep/doc2025915637501.pdf"),
    "moca": dict(source_org="Ministry of Civil Aviation", document="Annual Report 2025",
                 url="https://www.civilaviation.gov.in/sites/default/files/2026-04/annual-report-english-2025-moca.pdf"),
}


def M(value, unit, year, denominator, src, page=None, status="VERIFIED", granularity=None, url=None, document=None, note=None, **extra):
    s = dict(SRC[src])
    if url: s["url"] = url
    if document: s["document"] = document
    m = {"value": value, "unit": unit, "year": year, "denominator": denominator, **s, "page": page, "status": status}
    if granularity: m["granularity"] = granularity
    if note: m["note"] = note
    m.update(extra)
    return m


def GAP(metric, intended, why, try_next):
    return {"value": None, "status": "GAP", "metric": metric, "intended_granularity": intended, "reason": why, "recommended_source": try_next}


def STATE(*a, **k):
    k.setdefault("status", "STATE_OR_REGION_ONLY"); k.setdefault("granularity", "state (Bihar)")
    return M(*a, **k)


def page_of(txt_path, needle, marker=r"\f"):
    """1-based page number of first occurrence of needle in a pdftotext output (form-feed separated)."""
    t = pathlib.Path(txt_path).read_text()
    i = t.find(needle)
    return None if i < 0 else t.count("\f", 0, i) + 1


# ---------------------------------------------------------------- loaders
des = {r["district"]: r for r in json.loads((RAW / "des_districts_clean.json").read_text())}
nfhs = {}
for r in json.loads((RAW / "nfhs5_districts.json").read_text()):
    nfhs.setdefault(r["district"], {})[r["ind_no"]] = r
mpi = {r["district"]: r for r in json.loads((RAW / "niti_mpi_2023_districts.json").read_text())}
plfs = json.loads((RAW / "plfs_2025_bihar.json").read_text())
rbi_segments = json.loads((RAW / "rbi_hsis_2025_26_bihar.json").read_text())["segments"]


def rbi_series(table_no, title_must=None):
    """Merge year-aligned Bihar values across continuation segments of one RBI table."""
    out, pages, unit, title = {}, [], None, None
    for s in rbi_segments:
        if s["table_no"] != table_no or (title_must and title_must not in s["title"]):
            continue
        if "bihar_by_year" in s:
            out.update(s["bihar_by_year"]); pages.append(s["pdf_page"])
            unit = unit or s.get("unit"); title = title or s["title"]
    return out, pages, unit, title


def rbi_latest(table_no, unit, denom, title_must=None, scale=1.0, note=None):
    ser, pages, u, title = rbi_series(table_no, title_must)
    if not ser:
        return GAP(f"RBI HSIS table {table_no}", "state", "Bihar row not year-aligned in parse", "RBI HSIS 2025-26 manual table check")
    yrs = [y for y, v in ser.items() if v is not None]
    y = yrs[-1]
    return STATE(round(ser[y] * scale, 4), unit, y, denom, "rbi", page=pages[-1], note=note,
                 table=f"Table {table_no}: {title}", series={k: (None if v is None else round(v * scale, 4)) for k, v in ser.items()})


def nf(d, no, unit="percent"):
    r = nfhs[d].get(no)
    if not r or r["nfhs5"] is None:
        return GAP(f"NFHS-5 indicator {no}", "district", "not reported (na/* in fact sheet)", "NFHS-5 district fact sheet")
    m = M(r["nfhs5"], unit, "2019-21", r["indicator"], "nfhs5d", page=r["page"], url=r["url"],
          document=f"NFHS-5 (2019-21) District Fact Sheet — {d}, indicator {no}")
    if r.get("nfhs4") is not None:
        m["nfhs4_2015_16"] = r["nfhs4"]
    if r.get("flag5"):
        m["note"] = "Value in parentheses in source: based on 25-49 unweighted cases"
    return m


def des_m(d, field, unit, year, denom, note=None):
    r = des[d]; v = r.get(field)
    if v is None or (isinstance(v, float) and v != v):
        return GAP(field, "district", r.get("issue") or "missing in DES record", "Census 2011 PCA (censusindia.gov.in)")
    return M(v, unit, year, denom, "des", page=None, url="https://statedata.bihar.gov.in/dataLab/" + (r.get("des_request") or ""),
             note=note or (r.get("issue") if isinstance(r.get("issue"), str) else None))


def district_frame():
    return {d: {"division": D2DIV[d], "police_district_hub": NAMES["police_district_hubs"].get(d)} for d in DISTRICTS}


# ================================================================ 1. MACRO / FISCAL
def build_macro():
    dist = district_frame()
    for d in DISTRICTS:
        dist[d]["per_capita_gddp_current"] = des_m(d, "per_capita_gddp_current_inr", "INR", "2023-24",
                                                   "GDDP at current prices / projected district population 2023-24 (DES)")
        dist[d]["gddp_current"] = des_m(d, "gddp_current_inr_lakh", "INR_lakh", "2023-24", "Gross District Domestic Product, current prices")
        dist[d]["per_capita_gddp_constant_2011_12"] = GAP("per-capita GDDP at constant 2011-12 prices", "district",
                                                          "DES DataLab publishes district GDDP at current prices only",
                                                          "Bihar Economic Survey 2025-26 district income annex (not obtained)")
    prs = (RAW / "prs_bihar_budget_2026_27.txt").read_text()

    def prs_row(label):
        m = re.search(rf"^{re.escape(label)}\s+([-\d,]+)\s+([-\d,]+)\s+([-\d,]+)\s+[-\d%]+\s+([-\d,]+)", prs, re.M)
        return [float(x.replace(",", "")) for x in m.groups()] if m else None

    t2 = {k: prs_row(k) for k in ["Net Expenditure (E)", "Net Receipts (R)", "Fiscal Deficit (E-R)", "GSDP", "Total Expenditure"]}
    t3 = {k: prs_row(k) for k in ["Revenue Expenditure", "Capital Outlay"]}
    t4 = {k: prs_row(k) for k in ["Salaries", "Pension", "Interest payment"]}
    p2 = 2
    cols = ["2024-25 Actuals", "2025-26 BE", "2025-26 RE", "2026-27 BE"]
    fiscal = {}
    for lab, row in {**t2, **t3, **t4}.items():
        if row:
            fiscal[lab] = STATE(row[3], "INR_crore", "2026-27 BE", lab, "prs26", page=p2 if lab in t2 else 3,
                                series=dict(zip(cols, row)), price_basis="current")
    state = {
        "gsdp_current": rbi_latest(21, "INR_lakh", "GSDP at current prices (base 2011-12)", note="RBI table unit: ₹ lakh"),
        "gsdp_constant_2011_12": rbi_latest(22, "INR_lakh", "GSDP at constant 2011-12 prices"),
        "per_capita_nsdp_current": rbi_latest(19, "INR", "NSDP current prices / population"),
        "per_capita_nsdp_constant_2011_12": rbi_latest(20, "INR", "NSDP constant 2011-12 prices / population"),
        "gsva_current": rbi_latest(25, "INR_lakh", "GSVA at basic prices, current"),
        "gsva_crops_current": rbi_latest(29, "INR_lakh", "GSVA from crop production only (RBI HSIS note: 'Agriculture sector includes only crop production'), current"),
        "gsva_industry_current": rbi_latest(41, "INR_lakh", "GSVA industry (mining, manufacturing, utilities, construction), current"),
        "gsva_manufacturing_current": rbi_latest(33, "INR_lakh", "GSVA manufacturing, current"),
        "gsva_services_current": rbi_latest(49, "INR_lakh", "GSVA services, current"),
        "credit_deposit_ratio_sanction": rbi_latest(149, "percent", "SCB credit (by place of sanction) / deposits, end-March"),
        "credit_deposit_ratio_utilisation": rbi_latest(150, "percent", "SCB credit (by place of utilisation) / deposits, end-March"),
        "scb_deposits": rbi_latest(151, "INR_crore", "Scheduled commercial bank deposits, end-March"),
        "scb_credit": rbi_latest(152, "INR_crore", "Scheduled commercial bank credit, end-March"),
        "scb_credit_industry": rbi_latest(154, "INR_crore", "SCB credit to industry, outstanding end-March"),
        "scb_credit_agriculture": rbi_latest(153, "INR_crore", "SCB credit to agriculture, outstanding end-March"),
        "rrb_branches": rbi_latest(159, "count", "Regional Rural Bank branches, end-March"),
        "exports_usd_mn": rbi_latest(177, "USD_million", "Merchandise exports originating in Bihar"),
        "rural_wage_agri_labour_men": rbi_latest(113, "INR_per_day", "Average daily wage, men, general agricultural labourers"),
        "rural_wage_construction_men": rbi_latest(112, "INR_per_day", "Average daily wage, men, construction workers"),
        "fiscal_budget_2026_27": fiscal,
        "price_basis_note": "All monetary values tagged; *_current = current prices, *_constant_2011_12 = constant 2011-12 prices.",
    }
    # sector shares computed only from same-table, same-year RBI values (no external numbers)
    g = state["gsva_current"]; parts = {k: state[f"gsva_{k}_current"] for k in ("crops", "industry", "services")}
    if g.get("value") and all(p.get("year") == g["year"] for p in parts.values()):
        state["gsva_sector_shares_current"] = STATE(
            (lambda sh: {**sh, "livestock_forestry_fishing_residual": round(100 - sum(sh.values()), 1)})(
                {k: round(100 * p["value"] / g["value"], 1) for k, p in parts.items()}), "percent", g["year"],
            "sector GSVA / total GSVA (current prices), computed from RBI HSIS tables 25, 29 (crops only), 41, 49; residual = 100 - listed sectors "
            "(livestock, forestry, fishing are not separately tabulated in RBI HSIS)", "rbi", page=g["page"], derived=True)
    # projects / scheme inventory — text evidence quoted with page
    def quote(pat, txt, src, page_hint=None):
        m = re.search(pat, txt, re.S)
        return {"evidence": re.sub(r"\s+", " ", m.group(0))[:400], **SRC[src], "page": page_hint, "status": "VERIFIED"} if m else None
    av = (RAW / "pib_doc2025915637501.txt").read_text()
    moca = RAW / "moca_annual_report_2025.txt"
    projects = {
        "saat_nischay_3": quote(r"Saat Nishchay-3:.*?ease of living\.", prs, "prs26", 1),
        "imc_gaya_phase2_akic": quote(r"Industrial hubs:.*?fintech city\s+will also be developed\.", prs, "prs26", 1),
        "expressways_ebus": quote(r"Transport: Five new expressways.*?charging stations will be established\.", prs, "prs26", 1),
        "kisan_samman_state_topup": quote(r"Income support to farmers:.*?PM Kisan Samman Nidhi\.", prs, "prs26", 1),
        "mukhyamantri_mahila_rojgar": quote(r"The Mukhyamantri Mahila Rojgar Yojana was launched.*?enterprise\.", prs, "prs26", 2),
        "bihta_civil_enclave": quote(r"investment of ₹1,413 crore.*?50 lakh passengers", av, "pib_av", 1),
        "patna_new_terminal": quote(r"Patna Airport, developed at the cost of ₹1,200 crore approximately, was inaugurated", moca.read_text(), "moca",
                                    page_of(moca, "Patna Airport, developed at the cost")),
        "purnea_interim_terminal": quote(r"Purnea\s+Inauguration of Interim Terminal Building at Purnea\s+15\.09\.2025", moca.read_text(), "moca",
                                         page_of(moca, "Inauguration of Interim Terminal Building at Purnea")),
        "udan_small_airports_bihar": quote(r"Airports Authority of India and Bihar.*?Muzaffarpur\.", moca.read_text(), "moca",
                                           page_of(moca, "Madhubani and Muzaffarpur")),
    }
    gaps = [
        GAP("Udyam MSME registrations by district", "district", "Udyam portal dashboard not fetched", "udyamregistration.gov.in dashboard / MSME Ministry"),
        GAP("ASI registered factories & fixed capital", "state", "RBI tables 116-117 Bihar rows not parsed (layout)", "RBI HSIS 2025-26 tables 116-117 / MoSPI ASI 2023-24"),
        GAP("GST collections", "state", "not fetched", "GST Council / CBIC state-wise collections"),
        GAP("Petrol/diesel/LPG consumption", "district", "not fetched", "PPAC state-wise consumption"),
        GAP("Bank branches per lakh population (all SCBs)", "district", "RBI table 148 parsed only state totals", "RBI Database on Indian Economy / SLBC Bihar"),
        GAP("BIADA land bank, satellite townships, scheme execution bottlenecks", "district", "no official consolidated document obtained", "BIADA / Industries Dept Bihar; CAG audit reports"),
    ]
    return {"_meta": {"agent": "macro-fiscal-auditor", "built": TODAY, "skill": "official-india-data"},
            "state": state, "districts": dist, "projects_and_schemes": {k: v for k, v in projects.items() if v}, "gaps": gaps}


# ================================================================ 2. HUMAN CAPITAL / LABOUR
def build_human():
    dist = district_frame()
    for d in DISTRICTS:
        r = des[d]
        x = dist[d]
        x["population_census_2011"] = des_m(d, "census2011_population", "persons", "2011", "Census 2011 total population (as published by DES)")
        x["population_density"] = des_m(d, "pop_density_per_sqkm", "persons_per_sqkm", "2011", "Census 2011 population / area")
        if r.get("census2011_population") and r.get("census2011_urban_pop"):
            x["urban_share"] = M(round(100 * r["census2011_urban_pop"] / r["census2011_population"], 2), "percent", "2011",
                                 "urban population / total population (Census 2011, DES fields)", "des",
                                 url="https://statedata.bihar.gov.in/dataLab/" + r["des_request"], derived=True)
        else:
            x["urban_share"] = GAP("urban share", "district", r.get("issue") or "missing", "Census 2011 PCA")
        x["literacy_total"] = des_m(d, "literacy_total_pct", "percent", "2011", "literates / population aged 7+ (Census 2011)")
        x["literacy_female"] = des_m(d, "literacy_female_pct", "percent", "2011", "female literates / female population aged 7+ (Census 2011)")
        x["schools"] = des_m(d, "schools", "count", "as published on DES DataLab", "number of schools")
        x["pupil_teacher_ratio"] = des_m(d, "ptr", "ratio", "as published on DES DataLab", "pupils per teacher, all schools")
        x["women_literate_15_49"] = nf(d, 14)
        x["women_10plus_years_schooling_15_49"] = nf(d, 15)
        x["female_6plus_ever_attended_school"] = nf(d, 1)
        x["sex_ratio_total"] = nf(d, 3, "females_per_1000_males")
        x["sex_ratio_at_birth"] = nf(d, 4, "females_per_1000_males")
        x["population_below_15"] = nf(d, 2)
        x["child_marriage_women_20_24"] = nf(d, 16)
        x["education_18_25_attainment"] = GAP("Class 10/12/ITI/Graduate completion, ages 18-25", "district",
                                              "No official district table by this age band obtained; Bihar Caste-Based Survey 2023 publishes state/caste tables",
                                              "Bihar Caste-Based Survey 2023 (GAD) / Census 2011 C-08 tables")
        x["unemployment_rate"] = GAP("working-age unemployment rate", "district",
                                     "PLFS is representative only at State/UT level; no official district UR exists",
                                     "PLFS (state only) — see state block")
    p = plfs

    def pl(key, col, unit, denom, year="2025 (calendar year)"):
        rec = p[key]; v = rec.get("bihar", {}).get(col)
        return STATE(v, unit, year, denom, "plfs", page=rec["page"], table=rec["title"],
                     all_india=rec.get("all_india", {}).get(col) if isinstance(rec.get("all_india"), dict) else None)
    state = {
        "UR_15_59_usual_status": pl("UR_ps_ss_15_59", "total_person", "percent", "unemployed / labour force, persons aged 15-59, usual status (ps+ss)"),
        "UR_15plus_usual_status": pl("UR_ps_ss_15plus", "total_person", "percent", "unemployed / labour force, persons aged 15+, usual status (ps+ss)"),
        "UR_youth_15_29": pl("UR_ps_ss_15_29", "total_person", "percent", "unemployed / labour force, persons aged 15-29, usual status (ps+ss)"),
        "UR_youth_15_29_urban_female": pl("UR_ps_ss_15_29", "urban_female", "percent", "unemployed / labour force, urban females 15-29, ps+ss"),
        "UR_youth_15_29_urban": pl("UR_ps_ss_15_29", "urban_person", "percent", "unemployed / labour force, urban persons 15-29, ps+ss"),
        "UR_all_ages_cws": pl("UR_cws_all_ages", "total_person", "percent", "unemployed / labour force, all ages, current weekly status"),
        "LFPR_15_59": pl("LFPR_ps_ss_15_59", "total_person", "percent", "labour force / population aged 15-59, ps+ss"),
        "LFPR_15plus_female": pl("LFPR_ps_ss_15plus", "total_female", "percent", "female labour force / female population 15+, ps+ss"),
        "LFPR_15plus_female_rural": pl("LFPR_ps_ss_15plus", "rural_female", "percent", "rural female LF / rural female pop 15+"),
        "LFPR_15plus_female_urban": pl("LFPR_ps_ss_15plus", "urban_female", "percent", "urban female LF / urban female pop 15+"),
        "WPR_15_59": pl("WPR_ps_ss_15_59", "total_person", "percent", "workers / population aged 15-59, ps+ss"),
        "share_regular_salaried": pl("employment_status_total_persons", "regular_wage_salaried", "percent", "regular wage/salaried workers / all workers (ps+ss)"),
        "share_casual_labour": pl("employment_status_total_persons", "casual_labour", "percent", "casual labourers / all workers (ps+ss)"),
        "share_self_employed": pl("employment_status_total_persons", "all_self_employed", "percent", "self-employed / all workers (ps+ss)"),
        "avg_monthly_regular_wage": pl("avg_monthly_regular_wage_cws_INR", "total_person", "INR_per_month", "regular wage/salaried employees, CWS, preceding month"),
        "avg_daily_casual_wage": pl("avg_daily_casual_wage_cws_INR", "total_person", "INR_per_day", "casual labour (non-public works), CWS"),
        "attainment_15plus_secondary_and_above": pl("education_attainment_15plus_persons", "secondary_and_above", "percent", "persons 15+ who completed secondary or higher"),
        "attainment_15plus_graduate": pl("education_attainment_15plus_persons", "graduate", "percent", "persons 15+ whose highest completed level is graduate"),
        "attainment_15plus_postgraduate": pl("education_attainment_15plus_persons", "postgraduate_above", "percent", "persons 15+ whose highest level is PG & above"),
        "attainment_15plus_diploma": pl("education_attainment_15plus_persons", "diploma_certificate", "percent", "persons 15+ whose highest level is diploma/certificate"),
        "attainment_15plus_not_literate": pl("education_attainment_15plus_persons", "not_literate", "percent", "persons 15+ not literate"),
        "literacy_7plus": pl("literacy_rate_total", "person_7plus", "percent", "literates / persons aged 7+"),
        "dependency_ratio": pl("dependency_ratio_per100_15_64", "total", "per_100_persons_15_64", "(0-14 + 65+) per 100 persons aged 15-64"),
        "tfr_srs": rbi_latest(6, "children_per_woman", "Total fertility rate (SRS)"),
        "birth_rate_srs": rbi_latest(2, "per_1000_population", "Crude birth rate (SRS)"),
        "domestic_tourist_visits": rbi_latest(13, "million_visits", "Domestic tourist visits"),
        "foreign_tourist_visits": rbi_latest(178, "lakh_visits", "Foreign tourist visits"),
    }
    gaps = [
        GAP("Net out-migration rate & destination corridors", "district", "no official district migration table obtained (Census 2011 D-series not fetched)", "Census 2011 D-03/D-05 tables; PLFS migration module"),
        GAP("Remittance share", "state", "not obtained", "RBI remittance survey / NSS"),
        GAP("UDISE+ dropout (secondary/higher secondary)", "district", "UDISE+ portal not fetched", "udiseplus.gov.in district report cards"),
        GAP("AISHE GER 18-23 & college density", "district", "AISHE not fetched; RBI table 1 GER parse is state-level and column labels need manual mapping", "aishe.gov.in AISHE 2022-23 report"),
        GAP("MGNREGA demand vs supply; e-Shram registrations", "district", "nrega.nic.in / eshram.gov.in not fetched", "nrega.nic.in MIS R reports; eshram dashboard"),
        GAP("Census towns count", "district", "not in DES record", "Census 2011 Town Directory"),
    ]
    return {"_meta": {"agent": "human-capital-labour-auditor", "built": TODAY, "skill": "official-india-data",
                      "denominator_rule": "Unemployment always carries age band + status basis; education always carries cohort."},
            "state": state, "districts": dist, "gaps": gaps}


# ================================================================ 3. HEALTH / DISASTERS
def parse_nfhs6():
    t = (RAW / "nfhs6_bihar.txt").read_text()
    rows = {}
    for m in re.finditer(r"^(\d{1,3})\.\s+(.*?)\s+(\d[\d.,]*)\s+(\d[\d.,]*)\s+(\d[\d.,]*)\s+(\d[\d.,]*)\s*$", t, re.M):
        no = int(m.group(1))
        rows.setdefault(no, dict(indicator=re.sub(r"\d+\s*\(", "(", m.group(2)), urban=float(m.group(3)), rural=float(m.group(4)),
                                 total=float(m.group(5)), nfhs5=float(m.group(6))))
    return rows


def build_health():
    dist = district_frame()
    for d in DISTRICTS:
        x = dist[d]; r = mpi[d]
        x["mpi_headcount"] = M(r["nfhs5_headcount_pct"], "percent", "2019-21 (NFHS-5)", "population multidimensionally poor / total population", "niti",
                               page=r["page"], nfhs4_2015_16=r["nfhs4_headcount_pct"], crosscheck_page=r["crosscheck_page"])
        x["mpi_intensity"] = M(r["nfhs5_intensity_pct"], "percent", "2019-21 (NFHS-5)", "average deprivation share among the poor", "niti", page=r["page"])
        x["mpi_score"] = M(r["nfhs5_mpi"], "index_0_1", "2019-21 (NFHS-5)", "headcount × intensity", "niti", page=r["page"], nfhs4_2015_16=r["nfhs4_mpi"])
        for key, no in [("stunting_u5", 73), ("wasting_u5", 74), ("underweight_u5", 76), ("anaemia_children_6_59m", 81),
                        ("anaemia_women_15_49", 84), ("institutional_births", 42), ("full_immunisation_12_23m", 49),
                        ("improved_sanitation_hh_pop", 9), ("improved_drinking_water_hh_pop", 8), ("clean_cooking_fuel_hh", 10),
                        ("health_insurance_hh", 12), ("diarrhoea_prevalence_u5_2wk", 61), ("electricity_hh_pop", 7),
                        ("oop_per_delivery_public_facility", 39)]:
            x[key] = nf(d, no, "INR" if no == 39 else "percent")
        x["imr"] = GAP("Infant mortality rate", "district", "SRS publishes IMR at state level only; NFHS-5 district sheets do not report IMR",
                       "HMIS/CRS district reports (Bihar CRVS AAR — file >60MB not fetched)")
        x["hospital_beds_doctors_per_10k"] = GAP("beds & doctors per 10,000", "district", "not obtained", "Rural Health Statistics (HDIS) / Bihar Health Dept")
        x["disaster_deaths_5yr_avg"] = GAP("annual & 5-year avg deaths (flood/lightning/heat/cold)", "district",
                                           "only 2025 flood-season DMD reports obtained (flood deaths only)", "Bihar DMD annual reports; BSDMA; NCRB ADSI")
    # 2025 flood season (DMD) — affected-district list + deaths as published
    t = (RAW.parent.parent / "sources/bihar_dmd_flood_2025/03b6903b-5ff2-44e8-80bb-c5cbf632241a.txt").read_text()
    blk = re.search(r"\(Nalanda.*?\)", t, re.S).group(0).replace("No. of districts affected with Name", "")  # row label interleaved by layout
    affected = [ALIAS for ALIAS in (s.strip() for s in re.sub(r"[()\n]", " ", blk).split(",")) if ALIAS]
    affected = [ {"Gayaji": "Gaya"}.get(re.sub(r"\s+", " ", a), re.sub(r"\s+", " ", a)) for a in affected]
    for d in DISTRICTS:
        dist[d]["flood_affected_2025_season"] = M(d in affected, "boolean", "Monsoon 2025 (till 11-10-2025)",
                                                  "district listed by DMD among 23 flood-affected districts", "dmd", page=1)
    dist["Khagaria"]["flood_deaths_2025_season"] = M(2, "persons", "Monsoon 2025 (till 11-10-2025)", "human lives lost, district-wise as published", "dmd", page=1)
    n6 = parse_nfhs6()
    def s6(no, unit="percent"):
        r = n6.get(no)
        if not r: return GAP(f"NFHS-6 indicator {no}", "state", "parse miss", "NFHS-6 fact sheet p.21-23")
        return STATE(r["total"], unit, "2023-24 (NFHS-6)", r["indicator"], "nfhs6", page=43 if no <= 40 else 44,
                     urban=r["urban"], rural=r["rural"], nfhs5_2019_21=r["nfhs5"])
    state = {
        "imr_srs": rbi_latest(4, "per_1000_live_births", "infant deaths per 1,000 live births (SRS)"),
        "mmr_srs": rbi_latest(5, "per_100000_live_births", "maternal deaths per 100,000 live births (SRS)"),
        "death_rate_srs": rbi_latest(3, "per_1000_population", "crude death rate (SRS)"),
        "mpi_headcount_state": STATE(mpi_state := 33.76, "percent", "2019-21", "population multidimensionally poor", "rbi",
                                     page=next(s["pdf_page"] for s in rbi_segments if s["table_no"] == 10),
                                     note="RBI table 10 (from NITI MPI): Bihar 2015-16 = 51.89%, 2019-21 = 33.76%"),
        "tfr_nfhs6": s6(18, "children_per_woman"), "institutional_births_nfhs6": s6(35), "stunting_u5_nfhs6": s6(69),
        "wasting_u5_nfhs6": s6(70), "underweight_u5_nfhs6": s6(72), "full_immunisation_nfhs6": s6(44),
        "women_10plus_schooling_nfhs6": s6(12), "diarrhoea_u5_nfhs6": s6(57), "health_insurance_nfhs6": s6(7),
        "public_health_expenditure": rbi_latest(18, "INR_crore", "State public expenditure on health"),
        "heat_wave_days": rbi_latest(104, "days", "average number of heat-wave days (IMD)"),
        "cold_wave_days": rbi_latest(103, "days", "average number of cold-wave days (IMD)"),
        "flood_season_2025": STATE({"districts_affected": len(affected), "gram_panchayats_affected": 592, "population_affected_lakh": 47.44,
                                    "lives_lost": "Khagaria-2 (as published)", "persons_evacuated": 63319, "relief_camps": 18},
                                   "mixed", "Monsoon 2025 (till 11-10-2025)", "cumulative season totals as published", "dmd", page=1),
    }
    # beds (RBI table 17 raw row; column labels from header: rural/urban/total hospitals then beds)
    seg17 = next((s for s in rbi_segments if s["table_no"] == 17), None)
    if seg17 and len(seg17["bihar"]) >= 6:
        b = seg17["bihar"]
        state["govt_hospitals_beds_2022"] = STATE({"hospitals_rural": b[0], "hospitals_urban": b[1], "hospitals_total": b[2],
                                                   "beds_rural": b[3], "beds_urban": b[4], "beds_total": b[5]}, "count", "as on 31.12.2022",
                                                  "government hospitals and beds", "rbi", page=seg17["pdf_page"],
                                                  note="column order inferred from RBI table 17 header (hospitals R/U/T, beds R/U/T) — Wave 2 to confirm")
    gaps = [
        GAP("Lightning/heat/cold-wave deaths (annual, 5-yr avg)", "state & district", "NCRB ADSI portal exposes no PDF; Parliament answers unreachable", "NCRB ADSI 2024 Table 1.x; Bihar DMD annual report"),
        GAP("Crop & housing damage ₹ crore", "district", "DMD flood report shows 'crop area affected 0' for 2025; multi-year damage not obtained", "Bihar DMD / FMISC annual flood reports"),
        GAP("AES/JE, Kala-azar, Dengue, ADD deaths", "district", "IDSP/NVBDCP not fetched", "ncvbdc.mohfw.gov.in; IDSP weekly outbreaks"),
        GAP("City-wise specialty care capacity (AIIMS Patna/Darbhanga, medical colleges)", "facility", "not obtained", "NMC college list; AIIMS sites; Bihar Health Dept"),
        GAP("JJM tap-water coverage", "district", "JJM dashboard not fetched", "ejalshakti.gov.in JJM dashboard"),
    ]
    return {"_meta": {"agent": "health-disaster-auditor", "built": TODAY, "skill": "official-india-data"},
            "state": state, "districts": dist, "gaps": gaps}


# ================================================================ 4. GEO / INFRA
def build_geo():
    dist = district_frame()
    for d in DISTRICTS:
        x = dist[d]
        x["geo_area_sqkm"] = des_m(d, "geo_area_sqkm", "sq_km", "as published on DES DataLab", "district geographical area")
        x["foodgrain_production"] = des_m(d, "foodgrain_mt", "tonnes", "2023-24", "total foodgrain production")
        x["maize_production"] = des_m(d, "maize_mt", "tonnes", "2023-24", "maize production")
        x["rice_production"] = des_m(d, "rice_mt", "tonnes", "2023-24", "rice production")
        x["wheat_production"] = des_m(d, "wheat_mt", "tonnes", "2023-24", "wheat production")
        x["forest_area"] = des_m(d, "forest_area_ha", "hectares", "as published on DES DataLab", "recorded forest area")
        x["villages"] = des_m(d, "villages", "count", "as published on DES DataLab", "number of villages")
    mo = RAW / "shipmin_iwt_statistics_2024_25.txt"
    lad = []
    t = mo.read_text()
    for seg, depth in re.findall(r"^\s+((?:Kahalgaon|Sultanganj|Mahendrapur|Barh|Digha|Farakka)[A-Za-z ]* to [A-Za-z]+)\s+(\d\.\d)", t, re.M):
        lad.append({"stretch": re.sub(r"\s+", " ", seg), "lad_m": float(depth)})
    state = {
        "nh_length": rbi_latest(140, "km", "length of National Highways"),
        "sh_length": rbi_latest(143, "km", "length of State Highways"),
        "rail_route": rbi_latest(141, "km", "railway route length, end-March"),
        "road_length": rbi_latest(142, "km", "total road length, end-March"),
        "pmgsy_roads": rbi_latest(146, "km", "road constructed under PMGSY (cumulative)"),
        "per_capita_power_availability": rbi_latest(134, "kWh_per_capita", "electricity availability / population"),
        "installed_power_capacity": rbi_latest(136, "MW", "installed generation capacity (state + central share + private)"),
        "power_requirement": rbi_latest(137, "crore_units", "energy requirement"),
        "power_availability": rbi_latest(135, "crore_units", "energy availability"),
        "t_and_d_losses": rbi_latest(144, "percent", "transmission & distribution losses"),
        "teledensity": rbi_latest(145, "per_100_population", "telephones per 100 population"),
        "cold_storage_capacity": rbi_latest(98, "tonnes", "cold storage capacity"),
        "forest_cover": rbi_latest(99, "sq_km", "forest cover (FSI)"),
        "net_irrigated_area": rbi_latest(56, "thousand_ha", "net irrigated area"),
        "cropping_intensity": rbi_latest(57, "index_percent_can_exceed_100", "gross sown area / net sown area × 100"),
        "maize_production_state": rbi_latest(60, "thousand_tonnes", "coarse cereals production (maize dominant in Bihar)"),
        "fish_production": rbi_latest(93, "lakh_tonnes", "fish production"),
        "milk_production": rbi_latest(91, "thousand_tonnes", "milk production"),
        "fruit_production": rbi_latest(74, "thousand_tonnes", "total fruit production"),
        "vegetable_production": rbi_latest(75, "thousand_tonnes", "total vegetable production"),
        "annual_rainfall": rbi_latest(102, "mm", "sub-division annual rainfall (Bihar)"),
        "nw1_lad_bihar_stretches": STATE(lad, "metres", "2024-25", "least available depth targets by stretch (NW-1, Bihar section)", "mopsw",
                                         page=page_of(mo, "Kahalgaon to Sultanganj")),
        "nw1_cargo": STATE(16.38, "million_tonnes", "2024-25", "freight movement on NW-1 (whole waterway, Prayagraj–Haldia)", "mopsw",
                           page=page_of(mo, "The volume of freight movement on NW-1"), prior_year_2023_24=12.82),
        "nw1_terminals_bihar": STATE([{"terminal": "Patna (Gaighat)", "chainage_km": 955, "note": "fixed RCC terminal"},
                                      {"terminal": "IMT Kalughat", "chainage_km": 973, "capacity_teu_per_annum": 77000, "inaugurated": "2024-02-15"},
                                      {"terminal": "Bhagalpur", "chainage_km": 715, "note": "floating terminal"}],
                                     "list", "2024-25", "IWAI terminals in Bihar listed by MoPSW", "mopsw", page=page_of(mo, "IMT Kalughat (Ch. 973km.)")),
        "nw37_gandak_jetties": STATE("2 community jetties established on NW-37 in Bihar", "text", "2026", "as stated", "pib_ww",
                                     page=page_of(RAW / "pib_doc2026729936101_waterways.txt", "NW-37 in Bihar")),
        "airports": STATE([
            {"airport": "Patna (Jay Prakash Narayan Intl)", "status": "operational", "fact": "new terminal inaugurated 29.05.2025, ~₹1,200 crore", "src": "moca"},
            {"airport": "Bihta (civil enclave, AF station)", "status": "under construction", "fact": "foundation 29.05.2025; ₹1,413 crore; designed 50 lakh pax", "src": "pib_av/moca"},
            {"airport": "Darbhanga", "status": "operational (UDAN)", "fact": ">5 lakh passengers in FY2023-24; new terminal under development", "src": "pib_av/moca"},
            {"airport": "Gaya", "status": "operational (international)", "fact": "ILS/LPDME commissioned 15.05.2025", "src": "moca"},
            {"airport": "Purnea", "status": "operational from 15.09.2025", "fact": "interim terminal inaugurated 15.09.2025", "src": "moca"},
            {"airport": "Birpur, Madhubani, Muzaffarpur (+ others)", "status": "proposed (AAI–Bihar MoU, small airports)", "fact": "listed in MoCA AR 2025", "src": "moca"}],
            "list", "2025", "airport status as published", "moca", page=page_of(RAW / "moca_annual_report_2025.txt", "Inauguration of New Terminal Building of Patna"),
            note="Runway lengths, ICAO codes and MPPA not in obtained documents — Wave 3 must label design figures as proposals"),
    }
    gaps = [
        GAP("Rail density & EDFC alignment in Bihar", "district", "DFCCIL not fetched", "dfccil.com EDFC route map / Indian Railways"),
        GAP("Industrial feeder reliability, per-capita power by district", "district", "not obtained", "BSPHCL/NBPDCL/SBPDCL reports"),
        GAP("4G/5G & BharatNet village coverage", "district", "not obtained", "bbnl.nic.in / DoT"),
        GAP("Airport runway length, ICAO code, catchment", "facility", "AAI aerodrome data not fetched", "AAI AIP India (aim-india.aai.aero)"),
        GAP("River basin / floodplain polygons", "district", "no official GIS layer fetched", "FMISC Bihar flood-prone area maps; India-WRIS"),
    ]
    return {"_meta": {"agent": "geo-infra-logistics-auditor", "built": TODAY, "skill": "official-india-data"},
            "state": state, "districts": dist, "gaps": gaps}


def main():
    outs = {"macro_fiscal.json": build_macro(), "human_capital_labour.json": build_human(),
            "health_disasters.json": build_health(), "geo_infra.json": build_geo()}
    for f, o in outs.items():
        (ROOT / "data" / f).write_text(json.dumps(o, indent=1, ensure_ascii=False, default=str))
        n_state = len(o["state"]); n_d = sum(1 for d in o["districts"].values() for k, v in d.items() if isinstance(v, dict) and v.get("status") == "VERIFIED")
        n_gap = len(o["gaps"]) + sum(1 for d in o["districts"].values() for v in d.values() if isinstance(v, dict) and v.get("status") == "GAP")
        print(f"{f}: state metrics {n_state}, verified district values {n_d}, gap entries {n_gap}")


if __name__ == "__main__":
    main()
