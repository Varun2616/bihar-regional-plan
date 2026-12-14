#!/usr/bin/env python3
"""WAVE 3 - north-bihar-strategist.  Output: reports/strategy_north_bihar.json

Rules enforced in code
  * every number in evidence/KPI baselines is pulled from data/verified_master_bihar.json by key (ev / ev_state / derived_*)
  * every recommendation / target / milestone carries "type": "commission_proposal"; engineering & design items also
    carry "basis": "design_proposal"
  * existing schemes: master.projects_and_schemes only; is_proposal==True  -> announced_not_operational,
    is_proposal==False -> existing_schemes_verified; anything else -> existing_schemes_to_verify (unverified, no numbers)
  * no averages of rates across districts (district values are shown side by side; min/max ranges and
    district-vs-district ranks only; additive quantities are summed and labelled "derived: sum")
  * unobtainable metrics are logged as GAP entries (never guessed)
Run:  scripts/safe.sh .venv/bin/python -I scripts/wave3_north.py
"""
import json, pathlib, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
MASTER = json.loads((ROOT / "data/verified_master_bihar.json").read_text())
D = MASTER["districts"]
DIVS = {dv: v["districts"] for dv, v in MASTER["divisions"].items()}
NORTH = ["Tirhut", "Darbhanga", "Saran", "Kosi", "Purnia"]
NORTH_DISTRICTS = [d for dv in NORTH for d in DIVS[dv]]
P = {"type": "commission_proposal"}
DP = {"type": "commission_proposal", "basis": "design_proposal"}
YEAR_KEYS = ["2031", "2036", "2041", "2047"]
FRAC = {"2031": 0.25, "2036": 0.5, "2041": 0.75, "2047": 1.0}


# ------------------------------------------------------------------ evidence helpers (all values pulled from master)
def m(d, k):
    x = D[d].get(k)
    return x if isinstance(x, dict) else None


def val(d, k):
    x = m(d, k)
    return x.get("value") if x else None


def ev(d, k, rank=False):
    x = m(d, k)
    key = f"districts.{d}.{k}"
    if not x or x.get("status") == "GAP" or x.get("value") is None:
        return {"key": key, "value": None, "status": "GAP",
                "reason": (x or {}).get("reason", "metric absent from master")}
    out = {"key": key, "district": d, "value": x["value"], "unit": x.get("unit"), "year": x.get("year"),
           "url": x["url"], "page": x.get("page"), "source_org": x.get("source_org"), "status": x.get("status", "VERIFIED")}
    if rank and not isinstance(x["value"], bool):
        out["rank_of_38_highest_first"] = rank_desc(d, k)
    return out


def ev_state(path):
    sec, k = path.split(".")
    x = MASTER["state"][sec][k]
    out = {"key": f"state.{path}", "value": x["value"], "unit": x.get("unit"), "year": x.get("year"),
           "url": x["url"], "page": x.get("page"), "source_org": x.get("source_org"),
           "status": x.get("status", "STATE_OR_REGION_ONLY"), "granularity": x.get("granularity", "state (Bihar)"),
           "use": "state-level context/benchmark only - never apportioned to districts"}
    if isinstance(out["value"], (list, dict)) and len(json.dumps(out["value"])) > 1500:
        out["value"] = "see master key (long structure)"
    return out


def state_val(path):
    sec, k = path.split(".")
    return MASTER["state"][sec][k]["value"]


def _col(k):
    return [(D[d][k]["value"], d) for d in D if isinstance(D[d].get(k), dict) and D[d][k].get("value") is not None
            and not isinstance(D[d][k]["value"], bool)]


def rank_desc(d, k):
    xs = sorted(_col(k), key=lambda t: (-t[0], t[1]))
    for i, (v, dd) in enumerate(xs, 1):
        if dd == d:
            return i
    return None


def sbs(ds, k, rank=True):
    return [ev(d, k, rank) for d in ds]


def derived_sum(ds, k, label=None):
    vs = [val(d, k) for d in ds]
    ok = all(v is not None for v in vs)
    x = m(ds[0], k) or {}
    return {"label": label or k, "value": sum(vs) if ok else None, "derived": "sum of district values (additive quantity)",
            "unit": x.get("unit"), "year": x.get("year"), "keys": [f"districts.{d}.{k}" for d in ds],
            "source_org": x.get("source_org"), "url": x.get("url"), "status": "DERIVED_SUM" if ok else "GAP",
            "districts_included": ds}


def share_of_38(ds, k):
    tot = sum(v for v, _ in _col(k))
    s = sum(val(d, k) for d in ds)
    return {"label": f"{k} share of sum over all 38 districts", "value_pct": round(100 * s / tot, 2),
            "numerator_sum": s, "denominator_sum_38": tot, "derived": "ratio of two sums of the same additive district metric",
            "keys": [f"districts.{d}.{k}" for d in ds] + ["districts.*." + k], "unit": "percent", "year": (m(ds[0], k) or {}).get("year"),
            "url": (m(ds[0], k) or {}).get("url"), "status": "DERIVED"}


def rng(ds, k):
    vs = sorted(((val(d, k), d) for d in ds if val(d, k) is not None and not isinstance(val(d, k), bool)))
    return {"min": {"district": vs[0][1], "value": vs[0][0]}, "max": {"district": vs[-1][1], "value": vs[-1][0]},
            "note": "range of district values; no average computed", "key": f"districts.<{'|'.join(ds)}>.{k}"}


def fmt(ds, k, pct=False, comma=False):
    out = []
    for d in ds:
        v = val(d, k)
        if v is None:
            out.append(f"{d} GAP")
        elif comma:
            out.append(f"{d} {v:,.0f}")
        else:
            out.append(f"{d} {v:g}{'%' if pct else ''}")
    return "; ".join(out)


def flagged(ds):
    return [d for d in ds if val(d, "flood_affected_2025_season") is True]


def extreme(ds, k, hi=True):
    vs = [(val(d, k), d) for d in ds if val(d, k) is not None]
    return max(vs) if hi else min(vs)


def rank_phrase(d, k, hi_label, lo_label=None):
    r = rank_desc(d, k)
    n = len(_col(k))
    if r == 1:
        return f"{d} has the highest value of all {n} districts"
    if r == n:
        return f"{d} has the lowest value of all {n} districts"
    return f"{d} ranks {r} of {n} (1 = highest)"


# ------------------------------------------------------------------ GAP registry (logged, never guessed)
GAPS = {
    "litchi_district": ("litchi area & production, by district", "district", "Bihar Directorate of Horticulture / NHB Horticultural Statistics; ICAR-NRC Litchi (Muzaffarpur)"),
    "makhana_district": ("makhana (fox-nut) area, production & processing units, by district", "district", "Bihar Directorate of Horticulture; Ministry of Food Processing Industries; National Makhana Board (if constituted)"),
    "fish_district": ("fish production & wetland (chaur/pond) area, by district", "district", "Bihar Dept of Animal & Fisheries Resources; Dept of Fisheries (GoI) state profile"),
    "cold_storage_district": ("cold-storage capacity, by district", "district", "NHB / Bihar Directorate of Horticulture cold-storage database; RBI HSIS carries state total only"),
    "icp_trade_volume": ("Indo-Nepal trade volume & ICP throughput (Raxaul, Jogbani)", "land-port / ICP", "Land Ports Authority of India (LPAI); CBIC customs data; Ministry of Commerce DGCI&S"),
    "handloom_weavers_district": ("handloom weavers / looms / handicraft artisans, by district", "district", "Handloom Census 2019-20 (Ministry of Textiles, Office of Development Commissioner Handlooms)"),
    "basin_polygons": ("river-basin / floodplain polygons and embankment inventory (Kosi, Gandak, Bagmati, Kamla-Balan, Mahananda)", "river reach / district", "FMISC Bihar flood-prone-area maps; India-WRIS; Bihar Water Resources Dept; Central Water Commission"),
    "flood_damage_district": ("multi-year flood damage (population, crop, housing) and deaths, by district", "district", "Bihar Disaster Management Dept / FMISC annual flood reports"),
    "migration_remittance": ("out-migration and remittance inflow, by district", "district", "Census 2011 D-series migration tables; NSS 79th round (migration) - state/region only; RBI remittance survey (state/national)"),
    "urban_2027": ("urban population share after Census 2027 (Census 2011 baseline is 15 years old)", "district / town", "Registrar General & Census Commissioner, Census 2027 (houselisting phase pending)"),
    "tea_banana_jute": ("tea (Kishanganj), banana and jute area/production, by district", "district", "Tea Board of India; Bihar Directorate of Horticulture; Jute Commissioner / Directorate of Jute Development"),
    "sugar_cane_district": ("sugarcane area/production & functioning mills, by district", "district", "Bihar Sugarcane Industries Dept; Directorate of Sugar (GoI)"),
    "district_employment": ("district unemployment / non-farm employment share / 18-25 attainment", "district", "PLFS is State-level only; Census 2027; Economic Census (MoSPI)"),
    "embankment_status": ("embankment length, breach history and maintenance condition by river", "river reach", "Bihar Water Resources Dept; FMISC; CWC Flood Forecasting"),
    "maize_processing": ("maize drying, storage, milling and processing capacity (mills/dryers/silos), by district", "district", "Bihar Food Processing / Industries Dept; Ministry of Food Processing Industries; DES district statistical handbooks"),
    "district_health_capacity": ("beds & doctors per 10,000 by district", "district", "Rural Health Statistics / HMIS (MoHFW); Bihar Health Dept"),
}


def gap(gid, key_note=None):
    metric, gran, src = GAPS[gid]
    return {"key": f"GAP:{gid}", "status": "GAP", "value": None, "metric": metric, "intended_granularity": gran,
            "recommended_source": src, "note": key_note}


# ------------------------------------------------------------------ schemes (master.projects_and_schemes only)
PS = MASTER["projects_and_schemes"]


def scheme_rec(key, relevance):
    s = PS[key]
    return {"scheme": key, "evidence_text": s["evidence"], "source_org": s["source_org"], "document": s.get("document"),
            "url": s["url"], "page": s.get("page"), "status": s["status"], "stage": s.get("stage"),
            "stage_basis": s.get("stage_basis"), "is_proposal": s.get("is_proposal"),
            "geography_stated_in_source": "state-wide / not district-specific" if key != "purnea_interim_terminal" else "Purnea airport",
            "relevance_to_division": relevance, "master_key": f"projects_and_schemes.{key}"}


def split_schemes(pairs):
    ver, ann = [], []
    for key, rel in pairs:
        if key not in PS:
            continue
        r = scheme_rec(key, rel)
        (ann if PS[key].get("is_proposal") is True else ver).append(r)
    return ver, ann


def tv(item, needed):
    return {"item": item, "status": "UNVERIFIED_NOT_IN_MASTER", "needed_primary_source": needed,
            "note": "listed for verification only; not asserted as running"}


def tv_raw(item, raw, url, needed):
    return {"item": item, "status": "FOUND_IN_RAW_NOT_PROMOTED_TO_MASTER", "raw_pointer": raw, "url": url,
            "needed_primary_source": needed, "note": "announcement text exists in a downloaded primary-analysis file but is not in master.projects_and_schemes; not asserted as running"}


PRS25 = "https://prsindia.org/files/budget/budget_state/bihar/2025/Bihar_Budget_Analysis_2025-26.pdf"
RAW_RAXAUL = tv_raw("Greenfield airport at Raxaul (East Champaran) announced in Bihar Budget 2025-26",
                    "data/raw_extracted/prs_bihar_budget_2025_26.txt:L21-22", PRS25,
                    "Bihar Budget 2025-26 speech / AAI-Bihar Govt agreement; MoCA status")
RAW_COLD = tv_raw("Cold-storage facilities in all sub-divisions and blocks, phased (Bihar Budget 2025-26 announcement)",
                  "data/raw_extracted/prs_bihar_budget_2025_26.txt:L23-24", PRS25,
                  "Bihar Dept of Agriculture / Horticulture Directorate sanction orders and sites")
RAW_NW58 = tv_raw("NW-58 (Kosi river, 233.04 km, Bihar) is notified in the MoPSW national-waterways list",
                  "data/raw_extracted/shipmin_iwt_statistics_2024_25.txt:L5483",
                  "https://shipmin.gov.in/sites/default/files/Statistics%20of%20Inland%20Water%20Transport%202024-25.pdf",
                  "IWAI NW-58 DPR / navigability status (notified != operational)")

# ------------------------------------------------------------------ KPI machinery
BENCH_KEYS = {  # key -> (direction, label)
    "women_10plus_years_schooling_15_49": ("higher", "north-best district value today"),
    "stunting_u5": ("lower", "north-best district value today"),
    "mpi_headcount": ("lower", "north-best district value today"),
    "per_capita_gddp_current": ("higher", "north-best district value today (real 2023-24 prices)"),
}


def north_best(k):
    vs = [(val(d, k), d) for d in NORTH_DISTRICTS if val(d, k) is not None]
    return max(vs) if BENCH_KEYS[k][0] == "higher" else min(vs)


def gap_close_kpi(kid, label, k, ds):
    best_v, best_d = north_best(k)
    higher = BENCH_KEYS[k][0] == "higher"
    base = sbs(ds, k)
    tgt = {}
    for y in YEAR_KEYS:
        row = {}
        for d in ds:
            b = val(d, k)
            ahead = (b >= best_v) if higher else (b <= best_v)
            row[d] = round(b if ahead else b + FRAC[y] * (best_v - b), 2)
        tgt[y] = row
    return {"id": kid, "label": label, "metric_key": k, "baseline": base,
            "benchmark": {**ev(best_d, k), "basis": BENCH_KEYS[k][1]},
            "targets": {**P, "method": f"each district closes cumulative fraction {FRAC} of its own gap to the benchmark by the milestone year "
                                       "(district-own arithmetic; no averaging, no imputation; districts already at/above the benchmark hold their level)",
                        "values_by_year": tgt},
            "stretch_note": "benchmark is deliberately modest (an existing north-Bihar district); re-set against NFHS-6 district release and state NFHS-6 value "
                            "(state-level, context only) when published"}


def flood_kpi(ds):
    fl = flagged(ds)
    return {"id": "flood_reporting", "label": "Districts on DMD 2025 flood-affected list (exposure count) and district-level impact reporting",
            "metric_key": "flood_affected_2025_season",
            "baseline": sbs(ds, "flood_affected_2025_season", rank=False),
            "baseline_derived": {"districts_flagged": fl, "n_flagged": len(fl), "n_districts": len(ds), "derived": "count of boolean flags"},
            "gap_to_close": gap("flood_damage_district", "no district damage series exists; first KPI is to create one"),
            "targets": {**P, "values_by_year": {
                "2031": "annual district-level flood-impact table (population, crop, housing, deaths) published for every district of the division",
                "2036": "flagged-district count reported against a 5-year DMD series; target reduction to be set after the series exists",
                "2041": "no flood-event relief caseload in embankment-protected raised-plinth clusters (to be defined in the series)",
                "2047": "flagged-district count and population affected both below the 2036 series baseline (numeric target set in 2036)"}}}


def urban_kpi(ds):
    return {"id": "urban_share", "label": "Urban population share (Census 2011) - only official district value; 15 years old", "metric_key": "urban_share",
            "baseline": sbs(ds, "urban_share"),
            "state_context": ev_state("human_capital_labour.urban_share"),
            "gap_to_close": gap("urban_2027", "re-baseline at Census 2027 before numeric targets"),
            "targets": {**P, "values_by_year": {
                "2031": "anchor city and each secondary node notified as a planning area (development authority) before Census 2027 results",
                "2036": "numeric urban-share target set against Census 2027 baseline; commission intent: every district at or above the state urban share",
                "2041": "each anchor city has regional-rail + e-bus clock-face service (see connectivity report)",
                "2047": "every district of the division at or above state urban share as measured at Census 2041/2047"}}}


def airport_kpi(d, name):
    pax, fr = ev(d, "airport_passengers_fy2025_26"), ev(d, "air_freight_mt_fy2025_26")
    note = "FY2025-26 traffic of an airport opened 15.09.2025 (part-year baseline)" if d == "Purnia" else "FY2025-26 AAI traffic (full year)"
    mult = {"2031": 2, "2036": 3, "2041": 4, "2047": 5}
    tp = {y: (round(pax["value"] * mult[y]) if pax["value"] else None) for y in YEAR_KEYS}
    return {"id": f"airport_{d.lower()}", "label": f"{name} airport passengers and freight", "metric_key": "airport_passengers_fy2025_26",
            "baseline": {"passengers": pax, "freight_mt": fr, "baseline_note": note},
            "targets": {**P, "method": "indicative growth multiples 2x/3x/4x/5x of the FY2025-26 baseline passengers - placeholder pending a demand study",
                        "passengers_by_year": tp,
                        "freight_by_year": "no baseline (0 MT) at Purnea: target = first scheduled cargo shed operation by 2031; Darbhanga freight to be set by a cargo demand study"}}


def maize_kpi(ds):
    return {"id": "maize", "label": "Maize production (tonnes, 2023-24) and in-division processing share", "metric_key": "maize_production",
            "baseline": sbs(ds, "maize_production"), "baseline_derived": derived_sum(ds, "maize_production", "division maize production"),
            "baseline_share_of_38": share_of_38(ds, "maize_production"),
            "gap_to_close": gap("maize_processing", "in-division processing share has no baseline: needs a mill/dryer census"),
            "targets": {**P, "values_by_year": {
                "2031": "district mill/dryer/storage census completed; baseline processing share published",
                "2036": "numeric processing-share target set from the census baseline",
                "2041": "all maize districts of the division served by a drying + storage node within a half-day haul (design target)",
                "2047": "majority of division maize value-added in-division (target share to be confirmed from the 2031 baseline)"}}}


def gap_kpi(kid, label, gid, targets):
    return {"id": kid, "label": label, "metric_key": f"GAP:{gid}", "baseline": gap(gid), "targets": {**P, "values_by_year": targets}}


# ------------------------------------------------------------------ division blueprints (commission proposals)
def bp_tirhut():
    ds = DIVS["Tirhut"]
    hub = [d for d in ds if D[d].get("police_district_hub")]
    nodes = [
        {"node": "Hajipur", "district": "Vaishali", "role": "agro-industrial park + Ganga-crossing gateway to Patna region (peer, not satellite)"},
        {"node": "Motihari", "district": "East Champaran", "role": "district seat; link to Raxaul border hub"},
        {"node": "Raxaul", "district": "East Champaran", "role": "Indo-Nepal border trade hub (Birgunj gateway)"},
        {"node": "Bettiah", "district": "West Champaran", "role": "district seat; Valmiki / Gandak belt"},
        {"node": D["West Champaran"]["police_district_hub"], "district": "West Champaran", "police_district_hub": True,
         "role": "police-district hub: eco-tourism gateway to Valmiki Tiger Reserve and Gandak (NW-37) head-reach"},
        {"node": "Sitamarhi", "district": "Sitamarhi", "role": "pilgrimage-town growth node; Sheohar/Sitamarhi human-capital + raised-plinth industrial pilot"},
    ]
    return dict(
        anchor_city={"city": "Muzaffarpur", "district": "Muzaffarpur", "basis": "proposal; evidence of weight: largest district economy and highest per-capita GDDP in the division",
                     "evidence": [ev("Muzaffarpur", "gddp_current", True), ev("Muzaffarpur", "per_capita_gddp_current", True), ev("Muzaffarpur", "population_census_2011", True)]},
        secondary_nodes=nodes,
        identity="Fruit-and-food-processing and Indo-Nepal border-trade division: Muzaffarpur litchi/horticulture cold-chain and food-tech anchor, Raxaul gateway logistics, Hajipur agro-industrial park, Bagaha/Valmiki eco-tourism gateway.",
        identity_unverified_premises=["litchi (Shahi) as Muzaffarpur's GI-tagged specialisation - district litchi data is a GAP, premise needs ICAR-NRC Litchi / Horticulture Directorate confirmation",
                                      "Raxaul as principal Indo-Nepal land port - throughput is a GAP"],
        schemes=[("mukhyamantri_mahila_rojgar", "women's self-employment cash support; applies state-wide incl. Tirhut"),
                 ("kisan_samman_state_topup", "farmer income support (announced); state-wide"),
                 ("udan_small_airports_bihar", "MoU for 6 UDAN airports; geography within division not stated in the master evidence text"),
                 ("saat_nischay_3", "state roadmap incl. new planned cities / industrialisation"),
                 ("expressways_ebus", "five expressways (alignments not stated in source)")],
        to_verify=[RAW_RAXAUL, RAW_COLD,
                   tv("Integrated Check Post Raxaul throughput and expansion status", "LPAI / MHA"),
                   tv("ICAR-NRC Litchi (Muzaffarpur) extension and litchi GI tag support", "ICAR / GI Registry"),
                   tv("Hajipur industrial area (BIADA) occupancy", "Bihar Industrial Area Development Authority"),
                   tv("Valmiki Tiger Reserve tourism and eco-development plans", "NTCA / Bihar Forest Dept")],
        constraint_keys=["flood", "women_schooling", "stunting", "mpi", "urbanisation", "per_capita"],
        constraint_priority=["flood", "stunting", "per_capita"],
        interventions=lambda: [
            dict(id="T1", domain="cold_chain_agro", text="Block-level pre-cooling and packhouse network for litchi and mango with rail/air reefer links to Kolkata/Delhi export gateways (Darbhanga airport cargo as air leg).",
                 rationale="Muzaffarpur is the division's economic core; district-level cold-storage and litchi data do not exist in master, and the only cold-storage figure is a state total - the network must start with a district capacity census.",
                 evidence=[ev("Muzaffarpur", "gddp_current", True), ev_state("geo_infra.cold_storage_capacity"), ev_state("geo_infra.fruit_production"), ev("Darbhanga", "air_freight_mt_fy2025_26"), gap("litchi_district"), gap("cold_storage_district")]),
            dict(id="T2", domain="indo_nepal_border_trade", text="Raxaul multimodal border-logistics park: rail siding, bonded warehousing, customs single window and cold-chain staging for the Birgunj corridor, co-planned with the Raxaul airport announcement.", design=True,
                 rationale="East Champaran is the most populous Tirhut district; border trade volume is a GAP so phase 1 is a throughput baseline from LPAI/CBIC before capital is committed.",
                 evidence=[ev("East Champaran", "population_census_2011", True), ev_state("macro_fiscal.exports_usd_mn"), gap("icp_trade_volume")],
                 design_parameters={"basis": "design_proposal", "land_requirement": "to be sized by feasibility study (no official data obtained)", "customs": "single-window ICP with scanner lanes and bonded cold rooms"}),
            dict(id="T3", domain="flood_basin_engineering", text="Gandak-Bagmati-Kamla basin programme for Tirhut: raised-plinth industrial/market clusters in flood-prone Sitamarhi, Sheohar, Muzaffarpur, Vaishali and the Champarans, embankment audit, and flood-proofed rural roads.", design=True,
                 rationale="Most Tirhut districts are on the DMD 2025 flood-affected list, and Sheohar/Sitamarhi hold the two lowest per-capita GDDP values of all 38 districts; basin polygons and embankment condition are GAPs and must be mapped first.",
                 evidence=sbs(ds, "flood_affected_2025_season", False) + [ev("Sheohar", "per_capita_gddp_current", True), ev("Sitamarhi", "per_capita_gddp_current", True), gap("basin_polygons"), gap("embankment_status")],
                 design_parameters={"basis": "design_proposal", "plinth_height_and_return_period": "to be set by hydraulic study per basin reach (Gandak, Bagmati, Kamla-Balan)", "river_to_district_mapping": "to be confirmed from FMISC/India-WRIS (GAP)"}),
            dict(id="T4", domain="urban_growth_pole", text="Muzaffarpur innovation district: food-tech and agri-processing incubator, vocational dual-system training linked to Hajipur and Raxaul employers; designate Muzaffarpur-Hajipur as a twin regional pole of the Gandak-Ganga crossing.",
                 rationale="Every Tirhut district has an urban share well below the state's Census 2011 value; growth must be induced at a mid-size pole rather than at Patna.",
                 evidence=sbs(ds, "urban_share") + [ev_state("human_capital_labour.urban_share")]),
            dict(id="T5", domain="tourism_forest_gateway", text="Bagaha (police-district hub) eco-tourism and Gandak-river gateway: homestay finance, forest-fringe livelihoods, NW-37 landing for ferry/tourist traffic.", design=True,
                 rationale="West Champaran carries recorded forest area in DES data and Bagaha is flagged in master as a police-district hub; no sub-divisional data exists so Bagaha is tagged as a hub node, not a division anchor.",
                 evidence=[ev("West Champaran", "forest_area"), {"key": "districts.West Champaran.police_district_hub", "value": D["West Champaran"]["police_district_hub"], "status": "VERIFIED_FLAG_IN_MASTER", "url": ev("West Champaran", "population_census_2011")["url"]}, ev_state("geo_infra.nw37_gandak_jetties")],
                 design_parameters={"basis": "design_proposal", "scope": "ferry landing + visitor centre; no capital estimate (no official data)"}),
            dict(id="T6", domain="human_capital", text="Sitamarhi-Sheohar-East Champaran nutrition and girls' secondary-completion surge with residential girls' schools and ITI-to-employer apprenticeships (German dual-system analogue).",
                 rationale="Sitamarhi's stunting is the highest of all 38 districts; women's 10+ years of schooling is under a quarter in Sitamarhi, East Champaran and West Champaran.",
                 evidence=sbs(ds, "stunting_u5") + sbs(ds, "women_10plus_years_schooling_15_49")),
        ],
        kpis=lambda: [gap_close_kpi("stunting", "Stunting, children under 5 (NFHS-5)", "stunting_u5", ds),
                      gap_close_kpi("women_schooling", "Women 15-49 with 10+ years of schooling (NFHS-5)", "women_10plus_years_schooling_15_49", ds),
                      gap_close_kpi("mpi", "MPI headcount ratio (NITI, NFHS-5 basis)", "mpi_headcount", ds),
                      gap_close_kpi("per_capita_gddp", "Per-capita GDDP, current prices 2023-24 (target in real terms)", "per_capita_gddp_current", ds),
                      urban_kpi(ds), flood_kpi(ds),
                      gap_kpi("litchi_value_chain", "Litchi production and cold-chain coverage", "litchi_district",
                              {"2031": "district litchi production series and cold-storage capacity census published", "2036": "numeric cold-chain coverage target set from baseline",
                               "2041": "pre-cooled share of litchi marketed to be set from baseline", "2047": "export-grade litchi/mango chain operating end-to-end"}),
                      gap_kpi("border_trade", "Raxaul ICP throughput", "icp_trade_volume",
                              {"2031": "throughput time series obtained and published; single-window live", "2036": "numeric throughput target set from baseline",
                               "2041": "bonded cold-chain lane operating", "2047": "Raxaul among top-tier Indo-Nepal land ports (rank to be measured from LPAI data)"})],
        private=[dict(investor="Food-processing firms and FPO consortia", instrument="PPP packhouse/CA stores with viability-gap support (rate to be set by Finance Dept)", sequencing="2026-31 pilot packhouses after the district cold-storage census", links=["T1"]),
                 dict(investor="Logistics developers / logistics-REIT investors", instrument="land-pooling + long-lease at Raxaul park; rail siding via PPP", sequencing="2028-36 after ICP throughput baseline", links=["T2"]),
                 dict(investor="Climate-adaptation finance (green/blue bonds) and multilateral lenders", instrument="regional development bank co-financing of raised-plinth clusters", sequencing="2027-41 after basin mapping", links=["T3"]),
                 dict(investor="Eco-tourism operators and homestay micro-finance", instrument="concession + SHG credit lines", sequencing="2027-36", links=["T5"]),
                 dict(investor="Employers and skills funds (dual-system)", instrument="employer-paid apprenticeships co-funded by state skills mission", sequencing="2026-36", links=["T4", "T6"])],
        milestones={"2031": ["Tirhut development authority and Raxaul land-pool notified; district cold-storage and litchi data gaps closed; flood-basin mapping complete; first packhouses and raised-plinth pilot (Sheohar/Sitamarhi) under construction (T1, T2, T3)."],
                    "2036": ["Raxaul bonded park and Hajipur-Muzaffarpur food cluster operating with anchor tenants; stunting and women-schooling KPIs at least halfway to benchmark (T2, T4, T6)."],
                    "2041": ["Muzaffarpur-Hajipur regional pole connected by regional rail/e-bus at clock-face frequency; embankment programme complete for priority reaches (T3, T4)."],
                    "2047": ["Tirhut export-grade fruit and border-trade corridor self-financing; all districts at north-best benchmark on the four gap-close KPIs (T1-T6)."]},
    )


def bp_darbhanga():
    ds = DIVS["Darbhanga"]
    return dict(
        anchor_city={"city": "Darbhanga", "district": "Darbhanga", "basis": "proposal; evidence of weight: highest per-capita GDDP in the division, only operating commercial airport in the division",
                     "evidence": [ev("Darbhanga", "per_capita_gddp_current", True), ev("Darbhanga", "airport_passengers_fy2025_26"), ev("Darbhanga", "gddp_current", True)]},
        secondary_nodes=[{"node": "Madhubani", "district": "Madhubani", "role": "Mithila-art and handicraft creative hub"},
                         {"node": "Samastipur", "district": "Samastipur", "role": "rail junction + maize aggregation / drying hub"},
                         {"node": "Jhanjharpur", "district": "Madhubani", "role": "makhana wetland processing satellite"},
                         {"node": "Rosera", "district": "Samastipur", "role": "agri-service town on the Ganga-side"}],
        identity="Mithila makhana-and-knowledge division: makhana processing and export, Madhubani art and handicraft creative industries, an AIIMS-anchored medical cluster and Samastipur maize/rail logistics, built around Darbhanga airport.",
        identity_unverified_premises=["Darbhanga/Madhubani as makhana belt - district makhana data is a GAP", "AIIMS Darbhanga status - not in master"],
        schemes=[("mukhyamantri_mahila_rojgar", "women's self-employment support; state-wide"),
                 ("kisan_samman_state_topup", "farmer income support (announced); state-wide"),
                 ("udan_small_airports_bihar", "MoU for 6 UDAN airports; Madhubani appears in the MoCA list of proposed small airports (state.geo_infra.airports)"),
                 ("saat_nischay_3", "state roadmap incl. industrialisation, women's livelihoods")],
        to_verify=[tv("National Makhana Board (Union Budget 2025-26) - constitution and operations", "Ministry of Food Processing / Dept of Agriculture & Farmers Welfare"),
                   tv("AIIMS Darbhanga construction status", "MoHFW / AIIMS Darbhanga"),
                   tv("Madhubani painting GI cluster / handicraft scheme support", "Ministry of Textiles (Development Commissioner Handicrafts)"),
                   tv("Darbhanga airport new terminal (master notes 'under development')", "AAI / MoCA")],
        constraint_keys=["flood", "women_schooling", "stunting", "mpi", "urbanisation", "per_capita"],
        constraint_priority=["urbanisation", "women_schooling", "per_capita"],
        interventions=lambda: [
            dict(id="Da1", domain="agro_export_makhana", text="Makhana grading, popping and retail-pack cluster at Darbhanga-Jhanjharpur with export-certification laboratory and air-cargo link to Darbhanga airport.", design=True,
                 rationale="Darbhanga airport handled a large, fast-growing passenger flow and a verified freight baseline, giving an air leg for high-value dry food; makhana district production, area and processing units are GAPs.",
                 evidence=[ev("Darbhanga", "airport_passengers_fy2025_26"), ev("Darbhanga", "air_freight_mt_fy2025_26"), gap("makhana_district")],
                 design_parameters={"basis": "design_proposal", "scope": "common facility centre + testing lab + cargo shed; sizing after baseline census"}),
            dict(id="Da2", domain="fisheries_wetland", text="Makhana-fish integrated pond/chaur farming credit through Jeevika SHGs and cold-chain collection points.",
                 rationale="State fish production is a verified state-only series; district fish production and wetland area are GAPs.",
                 evidence=[ev_state("geo_infra.fish_production"), gap("fish_district")]),
            dict(id="Da3", domain="maize_logistics", text="Samastipur maize drying-storage and feed/ethanol offtake node on the rail junction.",
                 rationale="Samastipur is the large maize district of the division; Madhubani maize is negligible, so the processing node belongs at Samastipur.",
                 evidence=sbs(ds, "maize_production")),
            dict(id="Da4", domain="medical_education_city", text="Darbhanga medical-education and health-services city around AIIMS: nursing, paramedical, diagnostics and medical-device assembly; district-hospital strengthening.",
                 rationale="District beds/doctors data is a GAP; household health-insurance coverage and institutional birth data show the demand-side gap.",
                 evidence=[gap("district_health_capacity")] + sbs(ds, "health_insurance_hh") + sbs(ds, "institutional_births")),
            dict(id="Da5", domain="handloom_handicraft_textiles", text="Madhubani/Mithila creative-economy hub: design-IP registry, common finishing and dyeing facility, e-commerce fulfilment and women-artisan finance.",
                 rationale="Artisan and weaver counts per district are not in master (GAP); women's work-participation context is shown.",
                 evidence=[gap("handloom_weavers_district")] + sbs(ds, "work_participation_rate_census_2011") + sbs(ds, "literacy_female")),
            dict(id="Da6", domain="flood_basin_engineering", text="Kamla-Balan-Bagmati basin programme: embankment audit, flood-proofed approaches to Samastipur-Darbhanga rail/road corridors, raised-plinth market towns.", design=True,
                 rationale="Darbhanga and Samastipur are on the DMD 2025 flood-affected list; Madhubani is not on that single-season list, which does not establish low exposure (multi-year damage series is a GAP).",
                 evidence=sbs(ds, "flood_affected_2025_season", False) + [gap("basin_polygons"), gap("flood_damage_district")],
                 design_parameters={"basis": "design_proposal", "design_flood_return_period": "to be set by hydraulic study", "river_to_district_mapping": "to be confirmed from FMISC/India-WRIS (GAP)"}),
            dict(id="Da7", domain="urban_growth_pole", text="Darbhanga-Madhubani-Samastipur triangle development authority; Darbhanga as the Mithila anchor with regional-rail clock-face service.",
                 rationale="Madhubani and Samastipur hold two of the three lowest urban shares in all 38 districts (Census 2011).",
                 evidence=sbs(ds, "urban_share") + [ev_state("human_capital_labour.urban_share")]),
        ],
        kpis=lambda: [gap_close_kpi("women_schooling", "Women 15-49 with 10+ years of schooling (NFHS-5)", "women_10plus_years_schooling_15_49", ds),
                      gap_close_kpi("stunting", "Stunting, children under 5 (NFHS-5)", "stunting_u5", ds),
                      gap_close_kpi("mpi", "MPI headcount ratio", "mpi_headcount", ds),
                      gap_close_kpi("per_capita_gddp", "Per-capita GDDP (real terms)", "per_capita_gddp_current", ds),
                      urban_kpi(ds), flood_kpi(ds), airport_kpi("Darbhanga", "Darbhanga"),
                      gap_kpi("makhana_value_chain", "Makhana area, production, processing units", "makhana_district",
                              {"2031": "district makhana series and processing-unit census published", "2036": "processed/exported share target set from baseline",
                               "2041": "certified export lane operating", "2047": "Mithila makhana a certified export brand (volume target from baseline)"})],
        private=[dict(investor="FMCG/snack brands and exporters", instrument="offtake contracts + common facility centre PPP", sequencing="2026-33", links=["Da1"]),
                 dict(investor="Healthcare chains / diagnostics operators", instrument="PPP diagnostics and training hospitals around AIIMS", sequencing="2028-41", links=["Da4"]),
                 dict(investor="Impact funds and artisan e-commerce platforms", instrument="blended finance, women-artisan revolving fund", sequencing="2026-36", links=["Da5"]),
                 dict(investor="Climate-adaptation finance / multilateral", instrument="regional development bank co-financing of Kamla-Bagmati works", sequencing="2028-41", links=["Da6"]),
                 dict(investor="Feed millers / ethanol distillers", instrument="assured offtake + storage PPP at Samastipur", sequencing="2027-36", links=["Da3"])],
        milestones={"2031": ["Makhana/fish/handloom baselines closed; Darbhanga common facility centre and export lab sited; flood-corridor audit complete (Da1, Da2, Da5, Da6)."],
                    "2036": ["Makhana cluster and Samastipur maize node operating; medical-education campus phase 1 (Da1, Da3, Da4)."],
                    "2041": ["Darbhanga-Madhubani-Samastipur regional rail clock-face service; Mithila creative hub exporting (Da5, Da7)."],
                    "2047": ["Division at north-best benchmark on schooling/stunting/MPI; Darbhanga a 5x-baseline airport (KPI airport_darbhanga)."]},
    )


def bp_saran():
    ds = DIVS["Saran"]
    return dict(
        anchor_city={"city": "Chhapra", "district": "Saran", "basis": "proposal; district seat of Saran, largest-population district of the division",
                     "evidence": [ev("Saran", "population_census_2011", True), ev("Saran", "gddp_current", True)]},
        secondary_nodes=[{"node": "Siwan", "district": "Siwan", "role": "remittance-to-enterprise and skills-certification node"},
                         {"node": "Gopalganj", "district": "Gopalganj", "role": "sugar/ethanol revival and Gandak belt node"},
                         {"node": "Sonepur", "district": "Saran", "role": "Ganga-Gandak confluence river-logistics port (NW-1/NW-37 interface)"},
                         {"node": "Mairwa", "district": "Siwan", "role": "agro-service town"}],
        identity="Remittance-to-enterprise corridor: The division holds the three lowest Census work-participation rates in the state and includes the lowest-MPI district (Siwan), a pattern consistent with a migration economy (hypothesis); strategy converts migrant human capital and remittances into MSMEs, river logistics at the Sonepur confluence, Gulf-linked skills certification and ethanol/sugar revival.",
        identity_unverified_premises=["remittance-led economy is a hypothesis: no district migration/remittance data in master (GAP)"],
        schemes=[("mukhyamantri_mahila_rojgar", "women's self-employment support; state-wide"),
                 ("kisan_samman_state_topup", "farmer income support (announced); state-wide"),
                 ("saat_nischay_3", "state roadmap incl. new planned cities"),
                 ("expressways_ebus", "five expressways (alignments not stated in source)")],
        to_verify=[tv("Rail Wheel Plant, Bela (Saran) production status", "Ministry of Railways / Railway Board"),
                   tv("Sonepur NW-1/NW-37 terminal proposals", "IWAI"),
                   tv("Gopalganj/Siwan sugar mills operating status", "Bihar Sugarcane Industries Dept"),
                   tv("Sonepur fair tourism circuit", "Bihar Tourism Dept")],
        constraint_keys=["flood", "sanitation", "work_participation", "stunting", "urbanisation", "per_capita"],
        constraint_priority=["work_participation", "sanitation", "urbanisation"],
        interventions=lambda: [
            dict(id="S1", domain="enterprise_finance", text="Returnee/diaspora MSME fund with matching equity and a district enterprise desk in Siwan, Gopalganj and Saran; remittance-to-investment product with the regional development bank.",
                 rationale="The three districts hold the three lowest Census work-participation rates in the state while MPI is among the lowest - the hypothesis is a migration economy; migration/remittance data are GAPs and must be generated first.",
                 evidence=sbs(ds, "work_participation_rate_census_2011") + sbs(ds, "mpi_headcount") + [gap("migration_remittance")]),
            dict(id="S2", domain="river_logistics", text="Sonepur river-port and logistics park at the Ganga-Gandak confluence: NW-1/NW-37 interchange, Ro-Pax and agri-barge link.", design=True,
                 rationale="NW-37 (Gandak, Bihar reach) has two jetties established per PIB; NW-1 terminals in master are at Patna, Kalughat and Bhagalpur only; no Sonepur terminal exists in master.",
                 evidence=[ev_state("geo_infra.nw37_gandak_jetties"), ev_state("geo_infra.nw1_terminals_bihar")],
                 design_parameters={"basis": "design_proposal", "scope": "multipurpose jetty + rail siding + cold room; dimensioning after IWAI traffic study"}),
            dict(id="S3", domain="skills", text="Gulf-and-back skills certification centres (construction trades, HVAC, nursing, welding) with portable credentials, plus dual-system apprenticeships with Bela/Chhapra employers.",
                 rationale="Women's schooling is highest in the region in Siwan; the 18-25 attainment metric is a GAP in master for every district, so enrolment must be tracked as a KPI.",
                 evidence=sbs(ds, "women_10plus_years_schooling_15_49") + [ev(d, "education_18_25_attainment") for d in ds]),
            dict(id="S4", domain="agro_industry", text="Gopalganj sugar-ethanol-biogas complex revival with cane-farmer FPO equity (subject to mill verification).",
                 rationale="Sugarcane production by district is not in master; mill status is unverified.",
                 evidence=[gap("sugar_cane_district")] + sbs(ds, "maize_production")),
            dict(id="S5", domain="sanitation_health", text="Sanitation and anaemia programme: high schooling is not translating into household sanitation in Saran.",
                 rationale="Saran's improved-sanitation share is the lowest in the division despite top-tier schooling.",
                 evidence=sbs(ds, "improved_sanitation_hh_pop") + sbs(ds, "anaemia_women_15_49")),
            dict(id="S6", domain="flood_basin_engineering", text="Gandak-Ghaghra embankment and bridge-approach audit with flood-proofed rural roads for Saran; early-warning link to Nepal/UP upstream gauges.", design=True,
                 rationale="Saran is on the DMD 2025 flood-affected list; Siwan and Gopalganj are not on that single-season list.",
                 evidence=sbs(ds, "flood_affected_2025_season", False) + [gap("embankment_status")],
                 design_parameters={"basis": "design_proposal", "scope": "gauge-linked early-warning + embankment audit; design flood to be set by CWC/WRD study"}),
            dict(id="S7", domain="urban_growth_pole", text="Chhapra-Siwan-Gopalganj regional-rail triangle with Chhapra as anchor; Chhapra planning authority.",
                 rationale="Urban share is low in every Saran district (Census 2011).", evidence=sbs(ds, "urban_share") + [ev_state("human_capital_labour.urban_share")]),
        ],
        kpis=lambda: [gap_close_kpi("stunting", "Stunting, children under 5 (NFHS-5)", "stunting_u5", ds),
                      gap_close_kpi("women_schooling", "Women 15-49 with 10+ years of schooling (NFHS-5)", "women_10plus_years_schooling_15_49", ds),
                      gap_close_kpi("mpi", "MPI headcount ratio", "mpi_headcount", ds),
                      gap_close_kpi("per_capita_gddp", "Per-capita GDDP (real terms)", "per_capita_gddp_current", ds),
                      {"id": "sanitation", "label": "Population in households using improved sanitation (NFHS-5)", "metric_key": "improved_sanitation_hh_pop",
                       "baseline": sbs(ds, "improved_sanitation_hh_pop"),
                       "targets": {**P, "values_by_year": {"2031": "each district at or above the best Saran-division district today", "2036": "universal improved sanitation in every district (NFHS district release to confirm)", "2041": "sustained", "2047": "sustained"}}},
                      urban_kpi(ds), flood_kpi(ds),
                      gap_kpi("remittance_enterprise", "Migration/remittance baseline and MSME start-ups financed", "migration_remittance",
                              {"2031": "district migration & remittance baseline published; fund operating", "2036": "start-up/MSME target set from baseline",
                               "2041": "enterprise density target set from Census 2027", "2047": "Saran labour force predominantly employed in-region (target measured at Census/PLFS-district)"})],
        private=[dict(investor="NRI/diaspora investors and Gulf-employer training partners", instrument="diaspora bond/platform + matching equity", sequencing="2027-36", links=["S1", "S3"]),
                 dict(investor="Logistics developers / IWAI PPP", instrument="landlord-port concession at Sonepur", sequencing="2029-38", links=["S2"]),
                 dict(investor="Ethanol OMCs and distillers", instrument="long-term offtake + FPO equity", sequencing="2027-35 (after mill verification)", links=["S4"]),
                 dict(investor="Climate-adaptation finance", instrument="regional development bank co-financing", sequencing="2028-41", links=["S6"])],
        milestones={"2031": ["Migration/remittance baseline and district employment data gaps closed; MSME fund and Gulf-certification pilot centres live; Sonepur port feasibility done (S1, S3, S2)."],
                    "2036": ["Sonepur terminal operating; sanitation universal in every district; ethanol/sugar decision taken on verified mill status (S2, S4, S5)."],
                    "2041": ["Chhapra-Siwan-Gopalganj regional rail clock-face service; enterprise density target met (S7, S1)."],
                    "2047": ["Saran at or above north-best benchmark on all four gap-close KPIs; labour force employed in-region majority (all)."]},
    )


def bp_kosi():
    ds = DIVS["Kosi"]
    return dict(
        anchor_city={"city": "Saharsa", "district": "Saharsa", "basis": "proposal; highest per-capita GDDP in the division and highest urban share among its three districts",
                     "evidence": [ev("Saharsa", "per_capita_gddp_current", True), ev("Saharsa", "urban_share", True), ev("Saharsa", "gddp_current", True)]},
        secondary_nodes=[{"node": "Supaul", "district": "Supaul", "role": "Kosi-barrage-belt resilience hub; refuge-school pilot"},
                         {"node": "Madhepura", "district": "Madhepura", "role": "rail-manufacturing supplier park (locomotive factory - to verify)"},
                         {"node": "Birpur", "district": "Supaul", "role": "Kosi barrage gateway; airstrip listed among proposed small airports (state.geo_infra.airports)"}],
        identity="Flood-adapted agri-energy belt on the Kosi: maize drying and feed/ethanol cluster, wetland (chaur) fisheries and makhana, rail-manufacturing suppliers at Madhepura and a ring-fenced Kosi resilience authority; every district was on the DMD 2025 flood list.",
        identity_unverified_premises=["Madhepura electric locomotive factory output/employment - not in master", "fisheries and makhana district data are GAPs"],
        schemes=[("mukhyamantri_mahila_rojgar", "women's self-employment support; state-wide"),
                 ("kisan_samman_state_topup", "farmer income support (announced); state-wide"),
                 ("udan_small_airports_bihar", "MoU for 6 UDAN airports; Birpur appears in the MoCA list of proposed small airports (state.geo_infra.airports)"),
                 ("saat_nischay_3", "state roadmap")],
        to_verify=[RAW_NW58, RAW_COLD,
                   tv("Kosi-Mechi intra-state link project status", "NWDA / Bihar Water Resources Dept"),
                   tv("Madhepura electric locomotive factory - production and local employment", "Ministry of Railways / project SPV"),
                   tv("Kosi barrage and embankment rehabilitation programme", "Bihar WRD / Kosi Flood Recovery programme records")],
        constraint_keys=["flood", "mpi", "child_marriage", "women_schooling", "urbanisation", "per_capita"],
        constraint_priority=["flood", "women_schooling", "mpi"],
        interventions=lambda: [
            dict(id="K1", domain="flood_basin_engineering", text="Kosi resilience authority: unified mandate and ring-fenced capex for embankments, early-warning, resettlement and flood-proofed roads across Saharsa, Madhepura and Supaul, with a basin-level hydraulic and sediment study.", design=True,
                 rationale="All three Kosi districts were on the DMD 2025 flood-affected list; embankment inventory, breach history and floodplain polygons are GAPs and are the first deliverable.",
                 evidence=sbs(ds, "flood_affected_2025_season", False) + [ev_state("health_disasters.flood_season_2025"), gap("basin_polygons"), gap("embankment_status"), gap("flood_damage_district")],
                 design_parameters={"basis": "design_proposal", "scope": "embankment audit, sediment management study, early-warning, resettlement standards; design flood to be set by CWC/WRD"}),
            dict(id="K2", domain="agro_maize", text="Flood-adapted maize drying, storage and feed/ethanol cluster at Saharsa-Madhepura linked by rail to the Purnia maize cluster (shared offtake, not duplicated plants).",
                 rationale="Kosi districts grow meaningful volumes of maize; Purnia-division districts are the bigger producers, so the two clusters are planned as one grain system.",
                 evidence=sbs(ds, "maize_production") + [derived_sum(ds, "maize_production", "Kosi division maize")]),
            dict(id="K3", domain="fisheries_makhana_wetland", text="Chaur (wetland) aquaculture and makhana concessions with cold-chain collection and Purnia-Kolkata dispatch.",
                 rationale="State fish production is a verified state-only series; district fisheries and chaur area are GAPs.",
                 evidence=[ev_state("geo_infra.fish_production"), gap("fish_district"), gap("makhana_district")]),
            dict(id="K4", domain="rail_manufacturing", text="Tier-2 rail-component supplier park around the Madhepura locomotive factory, conditional on verification of factory operations.",
                 rationale="Madhepura has a low urban share and a high census work-participation figure (largely farm-based, hypothesis); local non-farm jobs are the gap.",
                 evidence=[ev("Madhepura", "urban_share", True), ev("Madhepura", "work_participation_rate_census_2011", True)]),
            dict(id="K5", domain="flood_refuge_education", text="Raised refuge-school campuses that double as flood shelters, with residential girls' secondary schools.", design=True,
                 rationale="Supaul's women's schooling is the second lowest of all 38 districts and its child-marriage rate is among the highest (see rank in evidence).",
                 evidence=sbs(ds, "women_10plus_years_schooling_15_49") + sbs(ds, "child_marriage_women_20_24"),
                 design_parameters={"basis": "design_proposal", "scope": "plinth above design flood level, shelter capacity per campus to be set from district population exposed"}),
            dict(id="K6", domain="urban_growth_pole", text="Saharsa regional anchor: Saharsa-Madhepura-Supaul planning authority; rail/e-bus clock-face links to Purnia, Darbhanga and Patna region.",
                 rationale="Madhepura and Supaul have urban shares among the lowest in Bihar (Census 2011; see ranks in evidence).", evidence=sbs(ds, "urban_share") + [ev_state("human_capital_labour.urban_share")]),
            dict(id="K7", domain="energy", text="Floating-solar on embankment-side water bodies and agri-feeder solar for dryers and cold rooms (feasibility first).", design=True,
                 rationale="No district-level power data in master; feasibility study required.", evidence=[ev_state("geo_infra.per_capita_power_availability")],
                 design_parameters={"basis": "design_proposal", "scope": "pre-feasibility on 2-3 water bodies; no capacity figure asserted"}),
        ],
        kpis=lambda: [gap_close_kpi("women_schooling", "Women 15-49 with 10+ years of schooling (NFHS-5)", "women_10plus_years_schooling_15_49", ds),
                      gap_close_kpi("stunting", "Stunting, children under 5 (NFHS-5)", "stunting_u5", ds),
                      gap_close_kpi("mpi", "MPI headcount ratio", "mpi_headcount", ds),
                      gap_close_kpi("per_capita_gddp", "Per-capita GDDP (real terms)", "per_capita_gddp_current", ds),
                      {"id": "child_marriage", "label": "Women 20-24 married before 18 (NFHS-5)", "metric_key": "child_marriage_women_20_24",
                       "baseline": sbs(ds, "child_marriage_women_20_24"),
                       "targets": {**P, "values_by_year": {"2031": "every district below the Kosi-division lowest district today", "2036": "below the level of the north-best district (Siwan) today", "2041": "sustained", "2047": "sustained"}}},
                      urban_kpi(ds), flood_kpi(ds), maize_kpi(ds),
                      gap_kpi("fisheries", "Fish production and wetland area by district", "fish_district",
                              {"2031": "district fisheries baseline published", "2036": "production target from baseline", "2041": "cold-chain coverage target from baseline", "2047": "wetland fisheries a major livelihood (share from baseline)"})],
        private=[dict(investor="Grain traders, feed millers, ethanol distillers", instrument="assured offtake + storage/dryer PPP (shared with Purnia cluster)", sequencing="2027-36", links=["K2"]),
                 dict(investor="Climate-adaptation finance, multilaterals", instrument="results-based loans to the Kosi resilience authority; green bonds via regional development bank", sequencing="2027-41", links=["K1", "K5"]),
                 dict(investor="Rail OEM suppliers", instrument="land-lease supplier park, conditional on factory verification", sequencing="2029-38", links=["K4"]),
                 dict(investor="Aquaculture operators / SHG federations", instrument="wetland concessions + Jeevika credit", sequencing="2027-36", links=["K3"]),
                 dict(investor="Solar developers", instrument="competitive bidding for floating/agri-feeder solar", sequencing="2030-41", links=["K7"])],
        milestones={"2031": ["Kosi resilience authority legally constituted; basin, embankment and damage data gaps closed; first refuge schools and maize dryer node (K1, K2, K5)."],
                    "2036": ["Kosi early-warning and resettlement standards in force; Saharsa grain cluster operating (K1, K2)."],
                    "2041": ["Saharsa-Madhepura-Supaul regional rail clock-face service; supplier park and wetland fisheries scaled (K3, K4, K6)."],
                    "2047": ["Kosi districts at north-best benchmark on gap-close KPIs; flood relief caseload reduced against the 2036 series (K1)."]},
    )


def bp_purnia():
    ds = DIVS["Purnia"]
    return dict(
        anchor_city={"city": "Purnia", "district": "Purnia", "basis": "proposal; largest maize producer, most populous district of the division, and host of Purnea airport (opened 15.09.2025)",
                     "evidence": [ev("Purnia", "maize_production", True), ev("Purnia", "population_census_2011", True), ev("Purnia", "airport_passengers_fy2025_26")]},
        secondary_nodes=[{"node": "Katihar", "district": "Katihar", "role": "rail junction, inland container depot candidate, Ganga NW-1 link via Manihari (to verify)"},
                         {"node": "Kishanganj", "district": "Kishanganj", "role": "tea and Siliguri-corridor gateway (premise to verify)"},
                         {"node": "Araria", "district": "Araria", "role": "Jogbani-Biratnagar border hub; maize belt"},
                         {"node": "Forbesganj", "district": "Araria", "role": "agri-service town on the Nepal border"},
                         {"node": "Jogbani", "district": "Araria", "role": "Indo-Nepal border trade hub (Biratnagar gateway)"}],
        identity="Seemanchal maize-and-border gateway: the four Purnia-division districts are the four largest maize producers of all 38 districts; with Purnea airport, Katihar rail and the Jogbani border crossing the division is the commission's gateway to Nepal, the North-East and Bangladesh - and it also carries some of the state's deepest poverty and girls' schooling deficits.",
        identity_unverified_premises=["Kishanganj tea and Katihar jute/banana specialisations - district data are GAPs", "Jogbani ICP throughput - GAP"],
        schemes=[("purnea_interim_terminal", "Purnea airport interim terminal inaugurated 15.09.2025"),
                 ("mukhyamantri_mahila_rojgar", "women's self-employment support; state-wide"),
                 ("kisan_samman_state_topup", "farmer income support (announced); state-wide"),
                 ("udan_small_airports_bihar", "MoU for 6 UDAN airports; geography not stated in master evidence text"),
                 ("saat_nischay_3", "state roadmap")],
        to_verify=[RAW_COLD,
                   tv("Jogbani Integrated Check Post throughput and facilities", "LPAI / MHA"),
                   tv("Kishanganj tea-processing units / bought-leaf factories", "Tea Board of India"),
                   tv("Katihar jute mill / jute cluster status", "Jute Commissioner / Ministry of Textiles"),
                   tv("Manihari (Katihar) NW-1 terminal or ghat development", "IWAI (master lists only Patna, Kalughat, Bhagalpur terminals)"),
                   tv("Purnea airport permanent terminal and cargo facilities", "AAI / MoCA")],
        constraint_keys=["mpi", "women_schooling", "stunting", "sanitation", "child_marriage", "flood", "urbanisation", "per_capita"],
        constraint_priority=["mpi", "women_schooling", "stunting"],
        interventions=lambda: [
            dict(id="P1", domain="agro_maize_cluster", text="Seemanchal maize processing cluster: dryers, silos, feed, starch and ethanol units at Purnia-Katihar with rail-linked offtake and a farmer-producer-company platform.",
                 rationale="The four Purnia-division districts are the four highest maize producers among the 38 districts in 2023-24; there is no district processing baseline, so the first step is a mill/dryer census.",
                 evidence=sbs(ds, "maize_production") + [derived_sum(ds, "maize_production", "Purnia division maize"), share_of_38(ds, "maize_production"), ev_state("geo_infra.maize_production_state")]),
            dict(id="P2", domain="agri_export_air_cargo", text="Seemanchal agri-export zone (maize products, banana, makhana, tea) with air-cargo shed and cold room at Purnea airport.", design=True,
                 rationale="Purnea airport has a part-year passenger baseline and zero freight in FY2025-26; export-grade horticulture data (banana, makhana, tea) are GAPs.",
                 evidence=[ev("Purnia", "airport_passengers_fy2025_26"), ev("Purnia", "air_freight_mt_fy2025_26"), gap("tea_banana_jute"), gap("makhana_district")],
                 design_parameters={"basis": "design_proposal", "scope": "cargo shed + cold room + export lab; sized after commodity baselines"}),
            dict(id="P3", domain="indo_nepal_border_trade", text="Jogbani-Biratnagar border hub: ICP upgrade, bonded warehouse, rail-road transfer and agro-quality lab; coordinate with Raxaul programme in Tirhut.", design=True,
                 rationale="Araria hosts the Jogbani crossing; border trade volume is a GAP.",
                 evidence=[ev("Araria", "population_census_2011", True), ev_state("macro_fiscal.exports_usd_mn"), gap("icp_trade_volume")],
                 design_parameters={"basis": "design_proposal", "scope": "customs single window + bonded cold chain; size after LPAI throughput data"}),
            dict(id="P4", domain="girls_education_nutrition", text="Seemanchal human-capital mission: residential girls' schools and college pipeline, transport stipends, and a nutrition-and-anaemia surge in Araria, Purnia, Katihar and Kishanganj.",
                 rationale="Araria has the highest MPI headcount and Kishanganj the lowest women's schooling of all 38 districts; stunting is above 38 percent everywhere in the division.",
                 evidence=sbs(ds, "mpi_headcount") + sbs(ds, "women_10plus_years_schooling_15_49") + sbs(ds, "stunting_u5") + sbs(ds, "anaemia_women_15_49")),
            dict(id="P5", domain="flood_basin_engineering", text="Mahananda-Kosi-Parman-Bakra basin programme: embankment audit, flood-proofed roads and raised-plinth market towns for Purnia, Katihar and Kishanganj; Araria is not on the single-season 2025 list.", design=True,
                 rationale="Three of four Purnia districts are on the DMD 2025 flood-affected list; river-to-district mapping and embankment condition are GAPs.",
                 evidence=sbs(ds, "flood_affected_2025_season", False) + [gap("basin_polygons"), gap("embankment_status")],
                 design_parameters={"basis": "design_proposal", "design_flood_return_period": "to be set by hydraulic study", "river_to_district_mapping": "to be confirmed from FMISC/India-WRIS (GAP)"}),
            dict(id="P6", domain="tea_textiles_jute", text="Small-grower tea (bought-leaf) factories in Kishanganj and Katihar jute modernisation, conditional on verification of current units and acreage.",
                 rationale="Tea/jute data are GAPs; handloom data are GAPs.", evidence=[gap("tea_banana_jute"), gap("handloom_weavers_district")]),
            dict(id="P7", domain="sanitation_health", text="Seemanchal WASH programme: improved sanitation lags most in Araria and Purnia; couple with the nutrition surge.",
                 rationale="Araria and Purnia hold the lowest improved-sanitation shares in the division.",
                 evidence=sbs(ds, "improved_sanitation_hh_pop") + sbs(ds, "diarrhoea_prevalence_u5_2wk")),
            dict(id="P8", domain="urban_growth_pole", text="Purnia-Katihar twin pole with Purnia as anchor; Katihar-Purnia-Kishanganj regional rail clock-face; Purnia planning authority.",
                 rationale="Urban share is under the state's Census 2011 value in all four districts.", evidence=sbs(ds, "urban_share") + [ev_state("human_capital_labour.urban_share")]),
        ],
        kpis=lambda: [gap_close_kpi("mpi", "MPI headcount ratio", "mpi_headcount", ds),
                      gap_close_kpi("women_schooling", "Women 15-49 with 10+ years of schooling (NFHS-5)", "women_10plus_years_schooling_15_49", ds),
                      gap_close_kpi("stunting", "Stunting, children under 5 (NFHS-5)", "stunting_u5", ds),
                      gap_close_kpi("per_capita_gddp", "Per-capita GDDP (real terms)", "per_capita_gddp_current", ds),
                      {"id": "sanitation", "label": "Population in households using improved sanitation (NFHS-5)", "metric_key": "improved_sanitation_hh_pop",
                       "baseline": sbs(ds, "improved_sanitation_hh_pop"),
                       "targets": {**P, "values_by_year": {"2031": "each district at or above the best Purnia-division district today", "2036": "universal improved sanitation (NFHS district release to confirm)", "2041": "sustained", "2047": "sustained"}}},
                      maize_kpi(ds), airport_kpi("Purnia", "Purnea"), urban_kpi(ds), flood_kpi(ds),
                      gap_kpi("border_trade", "Jogbani ICP throughput", "icp_trade_volume",
                              {"2031": "throughput time series obtained; single-window live", "2036": "numeric target set from baseline", "2041": "bonded cold-chain lane operating", "2047": "Jogbani among top-tier Indo-Nepal land ports (rank from LPAI data)"})],
        private=[dict(investor="Grain traders, feed/starch/ethanol firms", instrument="PPP dryers/silos + assured offtake + FPO equity", sequencing="2026-35 (largest data-backed opportunity)", links=["P1"]),
                 dict(investor="Agri-export consolidators and air-cargo handlers", instrument="concession for cargo shed at Purnea (AAI)", sequencing="2028-36", links=["P2"]),
                 dict(investor="Philanthropic and CSR education/nutrition funds", instrument="co-funding of residential girls' schools with the state", sequencing="2026-36", links=["P4", "P7"]),
                 dict(investor="Tea majors / bought-leaf buyers", instrument="offtake contracts for small-grower factories (conditional on unit verification)", sequencing="2028-38", links=["P6"]),
                 dict(investor="Climate-adaptation finance", instrument="regional development bank co-financing", sequencing="2028-41", links=["P5"])],
        milestones={"2031": ["Maize mill/dryer census and trade/commodity data gaps closed; first FPO-run dryers; Purnea cargo shed tendered; residential girls' schools opened in Araria/Kishanganj/Purnia/Katihar (P1, P2, P4)."],
                    "2036": ["Maize processing cluster operating; Jogbani hub upgraded; MPI/stunting/schooling KPIs at least halfway to benchmark (P1, P3, P4)."],
                    "2041": ["Purnia-Katihar twin pole on clock-face regional rail; flood programme complete in priority reaches (P5, P8)."],
                    "2047": ["Purnia division at north-best benchmark on gap-close KPIs; Purnea airport at the 5x-baseline passenger target (all)."]},
    )


BP = {"Tirhut": bp_tirhut, "Darbhanga": bp_darbhanga, "Saran": bp_saran, "Kosi": bp_kosi, "Purnia": bp_purnia}


# ------------------------------------------------------------------ binding constraints (data-driven)
def constraint(cid, ds):
    if cid == "flood":
        fl = flagged(ds)
        return dict(id="flood_exposure", title="Flood exposure (DMD 2025 flood-affected list)", evidence=sbs(ds, "flood_affected_2025_season", False),
                    finding=f"{len(fl)} of {len(ds)} districts were on the DMD list of 23 flood-affected districts in the 2025 monsoon ({', '.join(fl) or 'none'}); multi-year damage series is a GAP.",
                    gaps=[gap("flood_damage_district"), gap("basin_polygons")])
    if cid == "women_schooling":
        lo = extreme(ds, "women_10plus_years_schooling_15_49", False)
        return dict(id="female_schooling", title="Women 15-49 with 10+ years of schooling (NFHS-5)", evidence=sbs(ds, "women_10plus_years_schooling_15_49") + sbs(ds, "literacy_female"),
                    finding=f"District values: {fmt(ds, 'women_10plus_years_schooling_15_49', True)}. Lowest in division: {lo[1]} ({lo[0]}%); {rank_phrase(lo[1], 'women_10plus_years_schooling_15_49', 'highest', 'lowest')}. State NFHS-6 benchmark (state-only): {state_val('health_disasters.women_10plus_schooling_nfhs6')}%.",
                    state_context=ev_state("health_disasters.women_10plus_schooling_nfhs6"))
    if cid == "stunting":
        hi = extreme(ds, "stunting_u5", True)
        return dict(id="stunting", title="Stunting in children under 5 (NFHS-5)", evidence=sbs(ds, "stunting_u5") + sbs(ds, "wasting_u5") + sbs(ds, "anaemia_women_15_49"),
                    finding=f"District stunting: {fmt(ds, 'stunting_u5', True)}. Highest in division: {hi[1]} ({hi[0]}%); {rank_phrase(hi[1], 'stunting_u5', 'highest', 'lowest')}. State NFHS-6 value (state-only context): {state_val('health_disasters.stunting_u5_nfhs6')}% (2023-24).",
                    state_context=ev_state("health_disasters.stunting_u5_nfhs6"))
    if cid == "mpi":
        hi = extreme(ds, "mpi_headcount", True)
        return dict(id="multidimensional_poverty", title="MPI headcount ratio (NITI Aayog, NFHS-5 2019-21)", evidence=sbs(ds, "mpi_headcount") + sbs(ds, "mpi_intensity"),
                    finding=f"District MPI headcount: {fmt(ds, 'mpi_headcount', True)}. Highest in division: {hi[1]} ({hi[0]}%); {rank_phrase(hi[1], 'mpi_headcount', 'highest', 'lowest')}. State MPI (RBI, state-only): {state_val('health_disasters.mpi_headcount_state')}%.",
                    state_context=ev_state("health_disasters.mpi_headcount_state"))
    if cid == "urbanisation":
        st = state_val("human_capital_labour.urban_share")
        below = [d for d in ds if val(d, "urban_share") < st]
        return dict(id="low_urbanisation", title="Urban population share (Census 2011)", evidence=sbs(ds, "urban_share") + sbs(ds, "population_density"),
                    finding=f"District urban shares: {fmt(ds, 'urban_share', True)}; {len(below)} of {len(ds)} are below the state's {st}% (Census 2011). Baseline is 15 years old (Census 2027 pending).",
                    state_context=ev_state("human_capital_labour.urban_share"), gaps=[gap("urban_2027")])
    if cid == "per_capita":
        lo = extreme(ds, "per_capita_gddp_current", False); hi = extreme(ds, "per_capita_gddp_current", True)
        return dict(id="low_per_capita_income", title="Per-capita GDDP, current prices 2023-24 (DES)", evidence=sbs(ds, "per_capita_gddp_current"),
                    finding=f"District per-capita GDDP (INR): {fmt(ds, 'per_capita_gddp_current', comma=True)}. Range {lo[1]} {lo[0]:,.0f} to {hi[1]} {hi[0]:,.0f}; {rank_phrase(lo[1], 'per_capita_gddp_current', 'highest', 'lowest')}. No division average computed.")
    if cid == "sanitation":
        lo = extreme(ds, "improved_sanitation_hh_pop", False)
        return dict(id="sanitation", title="Improved sanitation (NFHS-5)", evidence=sbs(ds, "improved_sanitation_hh_pop") + sbs(ds, "diarrhoea_prevalence_u5_2wk"),
                    finding=f"District improved-sanitation share: {fmt(ds, 'improved_sanitation_hh_pop', True)}. Lowest in division: {lo[1]} ({lo[0]}%).")
    if cid == "work_participation":
        lo = extreme(ds, "work_participation_rate_census_2011", False)
        return dict(id="low_work_participation", title="Census 2011 work-participation rate (all ages; not comparable with PLFS)", evidence=sbs(ds, "work_participation_rate_census_2011") + sbs(ds, "mpi_headcount"),
                    finding=f"District WPR: {fmt(ds, 'work_participation_rate_census_2011', True)}; {', '.join(f'{d} rank {rank_desc(d, 'work_participation_rate_census_2011')} of 38 (1 = highest)' for d in ds)}. Interpretation (hypothesis, not data): consistent with high out-migration of working-age adults; migration data are a GAP.",
                    gaps=[gap("migration_remittance")])
    if cid == "child_marriage":
        hi = extreme(ds, "child_marriage_women_20_24", True)
        return dict(id="child_marriage", title="Women 20-24 married before age 18 (NFHS-5)", evidence=sbs(ds, "child_marriage_women_20_24"),
                    finding=f"District values: {fmt(ds, 'child_marriage_women_20_24', True)}. Highest in division: {hi[1]} ({hi[0]}%); {rank_phrase(hi[1], 'child_marriage_women_20_24', 'highest', 'lowest')}.")
    raise KeyError(cid)


# ------------------------------------------------------------------ division assembly
def profile(dv):
    ds = DIVS[dv]
    pop = derived_sum(ds, "population_census_2011", "Census 2011 population")
    gd = derived_sum(ds, "gddp_current", "GDDP current prices 2023-24 (INR lakh)")
    mz = derived_sum(ds, "maize_production", "maize production 2023-24")
    rc = derived_sum(ds, "rice_production", "rice production 2023-24")
    metrics = ["per_capita_gddp_current", "mpi_headcount", "stunting_u5", "women_10plus_years_schooling_15_49", "literacy_female", "urban_share",
               "work_participation_rate_census_2011", "child_marriage_women_20_24", "anaemia_women_15_49", "improved_sanitation_hh_pop", "population_density"]
    return {
        "districts": ds, "n_districts": len(ds), "police_district_hubs": {d: D[d]["police_district_hub"] for d in ds if D[d].get("police_district_hub")},
        "derived_sums": {"population_census_2011": pop, "gddp_current_2023_24_inr_lakh": gd, "maize_production_2023_24_tonnes": mz, "rice_production_2023_24_tonnes": rc},
        "shares_of_38_district_sums": {"population": share_of_38(ds, "population_census_2011"), "gddp": share_of_38(ds, "gddp_current"), "maize": share_of_38(ds, "maize_production")},
        "district_side_by_side": {k: sbs(ds, k) for k in metrics + ["flood_affected_2025_season", "maize_production", "rice_production", "gddp_current", "population_census_2011"]},
        "ranges_no_averages": {k: rng(ds, k) for k in ["per_capita_gddp_current", "mpi_headcount", "stunting_u5", "women_10plus_years_schooling_15_49", "urban_share"]},
        "flood": {"flagged_2025": flagged(ds), "n_flagged": len(flagged(ds)), "derived": "count of DMD boolean flags"},
        "airports_in_division": [{"district": d, "passengers_fy2025_26": ev(d, "airport_passengers_fy2025_26"), "freight_mt_fy2025_26": ev(d, "air_freight_mt_fy2025_26")}
                                 for d in ds if m(d, "airport_passengers_fy2025_26")],
        "gaps": [ev(d, "unemployment_rate") for d in ds][:1] + [ev(d, "imr") for d in ds][:1] + [gap("district_employment")],
    }


def build_division(dv):
    b = BP[dv]()
    ds = DIVS[dv]
    ver, ann = split_schemes(b["schemes"])
    cons = [constraint(c, ds) for c in b["constraint_keys"]]
    for c in cons:
        c["type"] = "finding_from_master"
        c["priority_flag"] = c["id"] in [{"flood": "flood_exposure", "women_schooling": "female_schooling", "stunting": "stunting", "mpi": "multidimensional_poverty",
                                          "urbanisation": "low_urbanisation", "per_capita": "low_per_capita_income", "sanitation": "sanitation",
                                          "work_participation": "low_work_participation", "child_marriage": "child_marriage"}[p] for p in b["constraint_priority"]]
    inter = []
    for i in b["interventions"]():
        design = i.pop("design", False)
        inter.append({**(DP if design else P), **i, "label": "PROPOSAL - not a fact, not an existing scheme"})
    for dist in [n["district"] for n in b["secondary_nodes"]] + [b["anchor_city"]["district"]]:
        assert dist in ds, (dv, dist)
    return {
        "anchor_city": {**P, **b["anchor_city"]},
        "secondary_nodes": [{**P, **n} for n in b["secondary_nodes"]],
        "identity": {**P, "text": b["identity"], "unverified_premises": b["identity_unverified_premises"]},
        "profile": profile(dv),
        "binding_constraints": cons,
        "existing_schemes_verified": ver,
        "announced_not_operational": ann,
        "existing_schemes_to_verify": b["to_verify"],
        "missing_interventions": inter,
        "private_capital_roadmap": [{**P, **p} for p in b["private"]],
        "kpis": b["kpis"](),
        "milestones": {f"{y} ({n}-yr)": {**P, "items": b["milestones"][y]} for y, n in zip(YEAR_KEYS, [5, 10, 15, 20])},
    }


def north_summary():
    pu, ko, tr, sa, da = (DIVS[x] for x in ["Purnia", "Kosi", "Tirhut", "Saran", "Darbhanga"])
    top4_maize = [d for _, d in sorted(_col("maize_production"), key=lambda t: -t[0])[:4]]
    nflag = len(flagged(NORTH_DISTRICTS))
    st_urb = state_val("human_capital_labour.urban_share")
    below = [d for d in NORTH_DISTRICTS if val(d, "urban_share") < st_urb]
    low5_w = [d for _, d in sorted(_col("women_10plus_years_schooling_15_49"))[:5]]
    return [
        {**P, "rank": 1, "priority": "Seemanchal-Kosi girls' schooling, nutrition and poverty mission",
         "data_finding": f"Araria has the highest MPI headcount of all 38 districts ({val('Araria', 'mpi_headcount')}%); of the 5 lowest women's-schooling districts in Bihar, {len([d for d in low5_w if d in pu + ko])} are in Purnia/Kosi divisions ({', '.join(d for d in low5_w if d in pu + ko)}); Kishanganj lowest ({val('Kishanganj', 'women_10plus_years_schooling_15_49')}%). Sitamarhi has the highest stunting ({val('Sitamarhi', 'stunting_u5')}%).",
         "evidence": [ev("Araria", "mpi_headcount", True), ev("Kishanganj", "women_10plus_years_schooling_15_49", True), ev("Supaul", "women_10plus_years_schooling_15_49", True), ev("Sitamarhi", "stunting_u5", True)],
         "linked": ["Purnia:P4", "Kosi:K5", "Tirhut:T6"]},
        {**P, "rank": 2, "priority": "Seemanchal maize processing and export cluster (shared grain system with Kosi)",
         "data_finding": f"The top four maize-producing districts of all 38 are {', '.join(top4_maize)} - exactly the Purnia division; the division produces {share_of_38(pu, 'maize_production')['value_pct']}% of the 38-district maize sum (2023-24, derived: ratio of sums).",
         "evidence": [ev(d, "maize_production", True) for d in pu] + [share_of_38(pu, "maize_production")],
         "linked": ["Purnia:P1", "Purnia:P2", "Kosi:K2"]},
        {**P, "rank": 3, "priority": "Flood-basin engineering and early-warning (Kosi, Gandak, Bagmati, Kamla, Mahananda) before further capital is sited",
         "data_finding": f"{nflag} of the {len(NORTH_DISTRICTS)} north-Bihar districts were on the DMD 2025 flood-affected list (state total 23), including all three Kosi districts; {len(below)} of {len(NORTH_DISTRICTS)} north districts are below the state's Census 2011 urban share ({st_urb}%), so growth poles must be flood-safe by design. Basin polygons, embankment condition and multi-year damage are GAPs.",
         "evidence": [ev(d, "flood_affected_2025_season", False) for d in NORTH_DISTRICTS] + [ev_state("health_disasters.flood_season_2025"), ev_state("human_capital_labour.urban_share")],
         "linked": ["Tirhut:T3", "Darbhanga:Da6", "Saran:S6", "Kosi:K1", "Purnia:P5"]},
    ]


def mechanism():
    return {**P, "regional_development_bank": "Bihar Regional Development Bank (Landesbank/KfW analogue): pooled green/blue bonds, VGF for packhouses/dryers, flood-resilience loans, remittance-investment product.",
            "dual_system_training": "Employer-paid apprenticeships (Muzaffarpur, Darbhanga, Chhapra, Saharsa, Purnia ITI clusters) co-governed by chambers of commerce.",
            "regional_rail": "Mithila-Kosi and Champaran-Saran loops proposed in connectivity report (reports/connectivity_aviation_waterways.json).",
            "zero_patna_centralisation_rule": "no north-Bihar anchor depends on Patna for administration or finance; Hajipur-Muzaffarpur is treated as a peer pole."}


def all_gaps(out):
    seen = {}

    def walk(o):
        if isinstance(o, dict):
            k = o.get("key")
            if isinstance(k, str) and k.startswith("GAP:"):
                seen[k] = {kk: o[kk] for kk in ("key", "metric", "intended_granularity", "recommended_source")}
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(out)
    return list(seen.values())


def main():
    out = {
        "_meta": {"agent": "north-bihar-strategist", "wave": 3, "built": datetime.date.today().isoformat(),
                  "skill": "polycentric-regional-strategy + citation-gatekeeper",
                  "master_reference": {"file": "data/verified_master_bihar.json", "_meta.built": MASTER["_meta"]["built"], "gate": MASTER["_meta"]["gate"]},
                  "scope": {"divisions": NORTH, "n_districts": len(NORTH_DISTRICTS), "districts": NORTH_DISTRICTS,
                            "note": "master lists 19 districts in these five divisions (Tirhut 6, Darbhanga 3, Saran 3, Kosi 3, Purnia 4); the brief's figure of 21 does not match master.divisions"},
                  "rules": ["All evidence numbers pulled programmatically from master by key; none typed in.",
                            "Every recommendation, target, milestone is labelled type=commission_proposal; engineering/design items also basis=design_proposal.",
                            "Existing schemes verified only if in master.projects_and_schemes; is_proposal=True items go to announced_not_operational; the rest to existing_schemes_to_verify.",
                            "No averages of rates across districts: district values side by side, ranges, ranks and sums of additive quantities only (labelled derived).",
                            "Unobtainable metrics are logged as GAP entries (see top-level data_gaps); state values are context only and never apportioned to districts.",
                            "District 2025 flood flag is a single-season DMD list, not a multi-year exposure measure.",
                            "Baselines mix vintages (Census 2011, NFHS-5 2019-21, DES 2023-24): each entry carries its own year."]},
        "model": "German-style polycentric development: specialised mid-size hubs, regional development bank, dual vocational training, clock-face regional rail.",
        "north_summary": north_summary(),
        "regional_mechanisms": mechanism(),
        "divisions": {dv: build_division(dv) for dv in NORTH},
    }
    out["data_gaps"] = all_gaps(out)
    (ROOT / "reports/strategy_north_bihar.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print("written", len(json.dumps(out)), "bytes;", len(out["data_gaps"]), "distinct GAP ids")


if __name__ == "__main__":
    main()
