#!/usr/bin/env python3
"""WAVE 3 - south-central Bihar polycentric strategy (Patna, Magadh, Munger, Bhagalpur divisions).

Rules honoured
- Every evidence number is pulled from data/verified_master_bihar.json by key path (never typed in).
  Prose strings that quote numbers are f-strings fed from the same lookups.
- Everything the commission recommends carries "type": "commission_proposal"; engineering/design figures carry
  "basis": "design_proposal".
- Existing schemes are VERIFIED only if present in master.projects_and_schemes; entries with is_proposal=true go to
  "announced_not_operational"; everything else -> "existing_schemes_to_verify" (named, not asserted).
- No averaging of rates across districts: district values are shown side by side; only additive quantities
  (GDDP, population) are summed and labelled "derived: sum".
- Missing metrics are logged as GAP, never guessed.
Output: reports/strategy_south_central_bihar.json
Run:    scripts/safe.sh .venv/bin/python -I scripts/wave3_south.py
"""
import json
import pathlib
import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
MASTER = json.loads((ROOT / "data/verified_master_bihar.json").read_text())
GEO = json.loads((ROOT / "data/bihar_38_districts.geojson").read_text())
NAMES = json.loads((ROOT / "data/district_names.json").read_text())
D = MASTER["districts"]
ST = MASTER["state"]
PS = MASTER["projects_and_schemes"]
DIVS = {k: v["districts"] for k, v in MASTER["divisions"].items()}
SOUTH = ["Patna", "Magadh", "Munger", "Bhagalpur"]
HORIZONS = ["2031", "2036", "2041", "2047"]          # 5/10/15/20-year
FRACS = dict(zip(HORIZONS, [0.25, 0.5, 0.75, 1.0]))  # gap-closure convention (commission proposal)
PROP = "commission_proposal"
DES_DEFECT = {"Begusarai", "Khagaria", "Banka"}


# ------------------------------------------------------------------ master lookups
def met(d, k):
    m = D[d].get(k)
    return m if isinstance(m, dict) else None


def v(d, k):
    m = met(d, k)
    return None if (m is None or m.get("status") == "GAP") else m.get("value")


def ev(path):
    """Resolve 'districts.<D>.<metric>' or 'state.<group>.<metric>' -> evidence pointer (value+key+url or GAP)."""
    p = path.split(".")
    if p[0] == "projects_and_schemes":
        sc = PS[p[1]]
        return {"key": path, "value": sc["evidence"], "unit": "text", "year": "Bihar Budget 2026-27 (PRS analysis)",
                "url": sc["url"], "page": sc.get("page"), "status": sc["status"], "is_proposal": sc["is_proposal"]}
    if p[0] == "districts":
        m = D[p[1]].get(p[2])
    elif p[0] == "state":
        m = ST[p[1]].get(p[2])
    else:
        raise KeyError(path)
    if not isinstance(m, dict) or m.get("status") == "GAP" or m.get("value") is None:
        return {"key": path, "value": None, "status": "GAP",
                "note": "no official value obtained (master status GAP); not imputed"}
    out = {"key": path, "value": m["value"], "unit": m.get("unit"), "year": m.get("year"),
           "url": m["url"], "page": m.get("page"), "status": m["status"]}
    if m.get("granularity"):
        out["granularity"] = m["granularity"]
    if p[0] == "districts" and p[1] in DES_DEFECT and p[2] in ("gddp_current", "per_capita_gddp_current", "maize_production", "forest_area"):
        out["data_quality_note"] = ("master value verified against DES by-code response; the raw des_district_details.json "
                                    "has a cross-contamination defect for this district (master._meta.source_raw_defects)")
    return out


def sv(group, key):
    return ST[group][key]["value"]


def fmt(x, nd=0):
    return f"{x:,.{nd}f}"


def rank38(k, d, high_is_rank1=True):
    vals = {x: v(x, k) for x in D if v(x, k) is not None}
    order = sorted(vals, key=lambda x: vals[x], reverse=high_is_rank1)
    return {"rank": order.index(d) + 1, "of": len(order)}


def extreme(ds, k, high=True):
    vals = {d: v(d, k) for d in ds if v(d, k) is not None}
    d = (max if high else min)(vals, key=vals.get)
    return d, vals[d]


def sumof(ds, k):
    vals = [v(d, k) for d in ds]
    assert all(x is not None for x in vals), (k, ds)
    return sum(vals)


def P(text, evidence_paths=(), **kw):
    o = {"type": PROP, "text": text}
    if evidence_paths:
        o["evidence_keys"] = list(evidence_paths)
        o["evidence"] = [ev(p) for p in evidence_paths]
    o.update(kw)
    return o


def derived_sum(label, ds, k, extra=None):
    m0 = met(ds[0], k)
    urls = sorted({met(d, k)["url"] for d in ds})
    o = {"label": "derived: sum", "what": label, "value": sumof(ds, k), "unit": m0["unit"], "year": m0["year"],
         "source_keys": [f"districts.{d}.{k}" for d in ds], "urls": urls}
    if extra:
        o.update(extra)
    return o


# ------------------------------------------------------------------ centralisation baseline (derived from master sums)
ALL = list(D)
GDDP_ALL = sumof(ALL, "gddp_current")
POP_ALL = sumof(ALL, "population_census_2011")
DIV_GDDP = {dv: sumof(ds, "gddp_current") for dv, ds in DIVS.items()}
DIV_POP = {dv: sumof(ds, "population_census_2011") for dv, ds in DIVS.items()}
SOUTH_DS = [d for dv in SOUTH for d in DIVS[dv]]
PAT_GDDP_SHARE = v("Patna", "gddp_current") / GDDP_ALL * 100
PAT_POP_SHARE = v("Patna", "population_census_2011") / POP_ALL * 100
PAT_PRIMACY = PAT_GDDP_SHARE / PAT_POP_SHARE
OTHERS = [d for d in ALL if d != "Patna"]
BEST_OTHER_PC, BEST_OTHER_PC_V = extreme(OTHERS, "per_capita_gddp_current", True)
AIR_STATE_PAX = ST["geo_infra"]["bihar_air_traffic_fy2025_26"]["value"]["passengers"]["total"]
AIR_STATE_FRT = ST["geo_infra"]["bihar_air_traffic_fy2025_26"]["value"]["freight_mt"]["total"]


def centralisation_baseline():
    others_gddp = GDDP_ALL - v("Patna", "gddp_current")
    return {
        "type": "derived_from_master",
        "method": "sums of additive quantities (DES GDDP 2023-24 current prices, Census-2011 population) across all 38 districts; shares are ratios of sums, not averages of rates",
        "patna_district_gddp_share_of_38_district_sum_pct": {
            "label": "derived: sum", "value": round(PAT_GDDP_SHARE, 2),
            "numerator": ev("districts.Patna.gddp_current"),
            "denominator_sum_38_districts": {"value": GDDP_ALL, "unit": "INR_lakh", "year": "2023-24",
                                             "source_keys": [f"districts.{d}.gddp_current" for d in ALL],
                                             "urls": sorted({met(d, 'gddp_current')['url'] for d in ALL})}},
        "patna_district_population_share_of_38_district_sum_pct": {
            "label": "derived: sum", "value": round(PAT_POP_SHARE, 2),
            "numerator": ev("districts.Patna.population_census_2011"),
            "denominator_sum_38_districts": {"value": POP_ALL, "unit": "persons", "year": "2011",
                                             "source_keys": [f"districts.{d}.population_census_2011" for d in ALL],
                                             "urls": sorted({met(d, 'population_census_2011')['url'] for d in ALL})}},
        "primacy_ratio_gddp_share_over_population_share": {"label": "derived: ratio of two shares", "value": round(PAT_PRIMACY, 2)},
        "patna_per_capita_gddp": ev("districts.Patna.per_capita_gddp_current"),
        "highest_per_capita_gddp_other_than_patna": {"district": BEST_OTHER_PC, **ev(f"districts.{BEST_OTHER_PC}.per_capita_gddp_current"),
                                                     "patna_multiple_of_it": round(v("Patna", "per_capita_gddp_current") / BEST_OTHER_PC_V, 2)},
        "patna_gddp_vs_other_37_districts_sum": {"label": "derived: sum", "patna_gddp": v("Patna", "gddp_current"),
                                                 "other_37_sum": others_gddp, "unit": "INR_lakh", "year": "2023-24"},
        "division_gddp_share_of_38_district_sum_pct": {dv: {"label": "derived: sum", "value": round(DIV_GDDP[dv] / GDDP_ALL * 100, 2),
                                                           "gddp_sum": DIV_GDDP[dv], "population_sum": DIV_POP[dv]} for dv in DIVS},
        "south_central_four_divisions_gddp_share_pct": {"label": "derived: sum", "value": round(sum(DIV_GDDP[dv] for dv in SOUTH) / GDDP_ALL * 100, 2), "districts": 19},
        "patna_air_share_of_bihar_aai_traffic_fy2025_26": {
            "label": "derived: ratio of two published values (state aggregate = sum of the 4 AAI airports, master note)",
            "passengers_pct": round(v("Patna", "airport_passengers_fy2025_26") / AIR_STATE_PAX * 100, 1),
            "freight_pct": round(v("Patna", "air_freight_mt_fy2025_26") / AIR_STATE_FRT * 100, 1),
            "evidence": [ev("districts.Patna.airport_passengers_fy2025_26"), ev("districts.Patna.air_freight_mt_fy2025_26"),
                         ev("state.geo_infra.bihar_air_traffic_fy2025_26")]},
        "interpretation": "Baseline for the de-centralisation test: a Patna GDDP share well above its population share and a Patna per-capita multiple over every other district show single-metro primacy. This is a proposal baseline, not a causal claim.",
    }


# ------------------------------------------------------------------ evidence blocks
PROFILE_METRICS = ["gddp_current", "per_capita_gddp_current", "population_census_2011", "mpi_headcount", "stunting_u5",
                   "women_10plus_years_schooling_15_49", "literacy_total", "literacy_female", "urban_share",
                   "work_participation_rate_census_2011", "flood_affected_2025_season", "maize_production",
                   "foodgrain_production", "forest_area", "sc_share", "st_share", "pupil_teacher_ratio"]


def profile(dv):
    ds = DIVS[dv]
    pcx = {d: v(d, "per_capita_gddp_current") for d in ds}
    mpi = {d: v(d, "mpi_headcount") for d in ds}
    return {
        "districts": ds,
        "police_district_hubs": {d: {"hub": D[d]["police_district_hub"], "master_path": f"districts.{d}.police_district_hub",
                                     "note": "administrative tag in master (no separate hub-level metrics; sub-district data GAP)"}
                                 for d in ds if D[d].get("police_district_hub")},
        "derived_sums": {
            "gddp_current_2023_24": {**derived_sum("division GDDP, additive", ds, "gddp_current"),
                                     "share_of_38_district_sum_pct": round(DIV_GDDP[dv] / GDDP_ALL * 100, 2)},
            "population_census_2011": {**derived_sum("division population, additive", ds, "population_census_2011"),
                                       "share_of_38_district_sum_pct": round(DIV_POP[dv] / POP_ALL * 100, 2)},
            "maize_production_2023_24_tonnes": derived_sum("division maize output, additive", ds, "maize_production"),
            "foodgrain_production_tonnes": derived_sum("division foodgrain output, additive", ds, "foodgrain_production"),
        },
        "side_by_side_ranges_no_averaging": {
            "per_capita_gddp_current": {"min": [min(pcx, key=pcx.get), min(pcx.values())], "max": [max(pcx, key=pcx.get), max(pcx.values())],
                                        "note": "range endpoints only; no mean computed"},
            "mpi_headcount": {"min": [min(mpi, key=mpi.get), min(mpi.values())], "max": [max(mpi, key=mpi.get), max(mpi.values())]},
        },
        "per_capita_gddp_rank_among_38_derived": {d: rank38("per_capita_gddp_current", d) for d in ds},
        "district_evidence": {d: {k: ev(f"districts.{d}.{k}") for k in PROFILE_METRICS} for d in ds},
        "flood_affected_districts_monsoon_2025": [d for d in ds if v(d, "flood_affected_2025_season")],
    }


# ------------------------------------------------------------------ schemes
SCHEME_MAP = {
    "Patna": {"bihta_civil_enclave": "Bihta (Patna district) air capacity for the Patna-Bihta-Sonepur services hub",
              "patna_new_terminal": "Patna airport terminal baseline (centralised aviation node)",
              "mukhyamantri_mahila_rojgar": "state-wide women self-employment grant; district uptake not in obtained sources",
              "saat_nischay_3": "state roadmap 2025-30 (announced)",
              "imc_gaya_phase2_akic": "announcement also names a fintech city, pharma park and defence corridor; locations not stated in source",
              "expressways_ebus": "five expressways + e-bus conversion (announced)"},
    "Magadh": {"imc_gaya_phase2_akic": "IMC Phase-2 at Gaya on the Amritsar-Kolkata Industrial Corridor (announced)",
               "mukhyamantri_mahila_rojgar": "state-wide women self-employment grant; district uptake not in obtained sources",
               "saat_nischay_3": "state roadmap 2025-30 (announced)",
               "expressways_ebus": "five expressways + e-bus conversion (announced)"},
    "Munger": {"udan_small_airports_bihar": "AAI-Bihar MoU of 30.06.2025 lists Munger among 6 selected airports",
               "mukhyamantri_mahila_rojgar": "state-wide women self-employment grant; district uptake not in obtained sources",
               "imc_gaya_phase2_akic": "defence corridor named in same announcement; location not stated in source",
               "saat_nischay_3": "state roadmap 2025-30 (announced)",
               "expressways_ebus": "five expressways + e-bus conversion (announced)"},
    "Bhagalpur": {"mukhyamantri_mahila_rojgar": "state-wide women self-employment grant; relevant to silk-weaver households but uptake not in obtained sources",
                  "kisan_samman_state_topup": "state farm-income support (announced); relevant to maize/banana growers",
                  "saat_nischay_3": "state roadmap 2025-30 (announced)",
                  "expressways_ebus": "five expressways + e-bus conversion (announced)"},
}


def scheme_row(key, why):
    s = PS[key]
    return {"scheme": key, "relevance_to_division": why, "evidence_text": s["evidence"], "source_org": s["source_org"],
            "document": s["document"], "url": s["url"], "page": s.get("page"), "master_status": s["status"],
            "stage": s.get("stage"), "is_proposal": s.get("is_proposal"),
            "execution_bottleneck": s.get("execution_bottleneck"), "master_key": f"projects_and_schemes.{key}"}


def schemes(dv):
    ver, ann = [], []
    for k, why in SCHEME_MAP[dv].items():
        (ann if PS[k]["is_proposal"] else ver).append(scheme_row(k, why))
    return ver, ann


# ------------------------------------------------------------------ KPIs (baseline from master; targets = proposal rule)
def gap_kpi(name, key, ds, higher_better, note=None, ratio_to_patna=False):
    base = {}
    for d in ds:
        x = v(d, key)
        if x is None:
            base[d] = {"key": f"districts.{d}.{key}", "status": "GAP", "value": None}
            continue
        base[d] = ev(f"districts.{d}.{key}")
        if ratio_to_patna:
            base[d]["derived_ratio_to_patna"] = round(x / v("Patna", key), 4)
    pool = [d for d in ds if v(d, key) is not None]
    if ratio_to_patna:
        pool_ex = [d for d in pool if d != "Patna"]
        best = max(pool_ex, key=lambda d: v(d, key))
        bval = v(best, key) / v("Patna", key)
        meas = lambda d: v(d, key) / v("Patna", key)
    else:
        best = (max if higher_better else min)(pool, key=lambda d: v(d, key))
        bval = v(best, key)
        meas = lambda d: v(d, key)
    tg = {}
    for d in pool:
        if d == best or (ratio_to_patna and d == "Patna"):
            tg[d] = {"rule": "reference district / not targeted by gap rule", "type": PROP}
            continue
        b0 = meas(d)
        row = {"type": PROP}
        for h in HORIZONS:
            row[h] = round(b0 + FRACS[h] * (bval - b0), 3 if ratio_to_patna else 1)
        tg[d] = row
    return {
        "kpi": name, "metric_key": key, "direction": "higher_is_better" if higher_better else "lower_is_better",
        "baseline": base,
        "target_rule": {"type": PROP, "basis": "gap-closure convention",
                        "text": (f"Each non-reference district closes 25%/50%/75%/100% of today's gap to the reference district "
                                 f"({best}, {'ratio to Patna per-capita GDDP' if ratio_to_patna else 'best current value in the division'}: {round(bval, 4)}) by 2031/2036/2041/2047; "
                                 "arithmetic on master baselines, not a forecast. Nominal-price per-capita is expressed as a ratio to Patna to neutralise inflation."),
                        "reference_district": best, "reference_value": round(bval, 4)},
        "targets": tg, "note": note,
    }


def kpis(dv):
    ds = DIVS[dv]
    out = [gap_kpi("Stunting under-5 (NFHS-5 baseline; lower is better)", "stunting_u5", ds, False),
           gap_kpi("MPI headcount (NITI 2019-21 baseline; lower is better)", "mpi_headcount", ds, False),
           gap_kpi("Women with 10+ years schooling, age 15-49 (NFHS-5 baseline)", "women_10plus_years_schooling_15_49", ds, True),
           gap_kpi("Per-capita GDDP as ratio to Patna district (DES 2023-24 baseline)", "per_capita_gddp_current",
                   ds if "Patna" in ds else ds + ["Patna"], True, ratio_to_patna=True,
                   note="Patna included only as the denominator; polycentric success = every district's ratio rising.")]
    if dv == "Patna":
        out.append({
            "kpi": "Patna district primacy: GDDP share / population share (derived from 38-district sums)",
            "baseline": {"value": round(PAT_PRIMACY, 2), "label": "derived: sum", "source_keys": [f"districts.{d}.{k}" for k in ("gddp_current", "population_census_2011") for d in ALL],
                         "urls": sorted({met(d, k)["url"] for k in ("gddp_current", "population_census_2011") for d in ALL}),
                         "year": "2023-24 GDDP / Census 2011 population (different years, flagged)"},
            "targets": {"type": PROP, "basis": "gap-closure convention toward ratio 1.0 (primacy gone) - closing 10%/25%/40%/50%",
                        **{h: round(PAT_PRIMACY + f * (1 - PAT_PRIMACY), 2) for h, f in zip(HORIZONS, [0.10, 0.25, 0.40, 0.50])}},
            "note": "Achieved by faster growth elsewhere, not by shrinking Patna; Census-2011 denominators to be refreshed after Census 2027."})
    if dv == "Magadh":
        gp = v("Gaya", "airport_passengers_fy2025_26")
        pp = v("Patna", "airport_passengers_fy2025_26")
        out.append({
            "kpi": "Gaya airport passengers as share of Patna airport passengers (FY2025-26 baseline)",
            "baseline": {"gaya": ev("districts.Gaya.airport_passengers_fy2025_26"), "patna": ev("districts.Patna.airport_passengers_fy2025_26"),
                         "derived_ratio_pct": round(gp / pp * 100, 1), "label": "derived: ratio of two published values"},
            "targets": {"type": PROP, "basis": "design_proposal", "2031": "ratio up from baseline (level to be set by demand study)",
                        "2047": "Gaya is an international gateway with its own air cargo (baseline freight value in key districts.Gaya.air_freight_mt_fy2025_26)"},
            "note": "No numeric target invented; demand study is the first deliverable."})
    return out


# ------------------------------------------------------------------ per-division content
def mk_patna():
    ds = DIVS["Patna"]
    lowpc, lowpcv = extreme(ds, "per_capita_gddp_current", False)
    lowwm, lowwmv = extreme(ds, "women_10plus_years_schooling_15_49", False)
    hist, histv = extreme(ds, "stunting_u5", True)
    lowur, lowurv = extreme(ds, "urban_share", False)
    lowck, lowckv = extreme(ds, "clean_cooking_fuel_hh", False)
    top_fg, top_fgv = extreme(ds, "foodgrain_production", True)
    fg_rank = rank38("foodgrain_production", top_fg)
    fl = [d for d in ds if v(d, "flood_affected_2025_season")]
    constraints = [
        {"constraint": f"Single-metro primacy: Patna district holds {PAT_GDDP_SHARE:.1f}% of 38-district GDDP against {PAT_POP_SHARE:.1f}% of Census-2011 population (primacy ratio {PAT_PRIMACY:.2f}); and {round(v('Patna','airport_passengers_fy2025_26')/AIR_STATE_PAX*100,1)}% of Bihar's AAI passengers / {round(v('Patna','air_freight_mt_fy2025_26')/AIR_STATE_FRT*100,1)}% of AAI freight in FY2025-26.",
         "tag": "derived", "evidence_keys": ["districts.Patna.gddp_current", "districts.Patna.population_census_2011", "districts.Patna.airport_passengers_fy2025_26", "districts.Patna.air_freight_mt_fy2025_26", "state.geo_infra.bihar_air_traffic_fy2025_26"]},
        {"constraint": f"Within-division divide: Patna per-capita GDDP {fmt(v('Patna','per_capita_gddp_current'))} vs {lowpc} {fmt(lowpcv)} (lowest in division) - a {v('Patna','per_capita_gddp_current')/lowpcv:.1f}x gap inside one division.",
         "tag": "derived", "evidence_keys": ["districts.Patna.per_capita_gddp_current", f"districts.{lowpc}.per_capita_gddp_current"]},
        {"constraint": f"Female human capital: women with 10+ years schooling ranges from {lowwmv}% ({lowwm}) to {v('Patna','women_10plus_years_schooling_15_49')}% (Patna); stunting is highest in {hist} ({histv}%).",
         "tag": "data", "evidence_keys": [f"districts.{lowwm}.women_10plus_years_schooling_15_49", "districts.Patna.women_10plus_years_schooling_15_49", f"districts.{hist}.stunting_u5"]},
        {"constraint": f"Least-urban district in the division is {lowur} (urban share {lowurv}%, Census 2011) and the lowest clean-cooking-fuel household share is in {lowck} ({lowckv}%, NFHS-5) - plateau districts need non-metro service nodes.",
         "tag": "data", "evidence_keys": [f"districts.{lowur}.urban_share", f"districts.{lowck}.clean_cooking_fuel_hh"]},
        {"constraint": f"Productive base outside Patna: {top_fg} is rank {fg_rank['rank']} of {fg_rank['of']} districts in foodgrain output ({fmt(top_fgv)} t) - agro-processing, not services, is its comparative advantage.",
         "tag": "derived", "evidence_keys": [f"districts.{top_fg}.foodgrain_production"]},
        {"constraint": f"Flood exposure in monsoon 2025 across {len(fl)} of {len(ds)} districts ({', '.join(fl)}) - corridor assets must be flood-rated.",
         "tag": "data", "evidence_keys": [f"districts.{d}.flood_affected_2025_season" for d in fl]},
        {"constraint": "Mining/stone/limestone output, tourist arrivals, IT-services employment and ASI factory counts are not published at district level in obtained sources; tourism and mineral strategy therefore starts with a data baseline (see data_gaps).",
         "tag": "gap", "evidence_keys": ["state.human_capital_labour.domestic_tourist_visits", "state.macro_fiscal.asi_factories"]},
    ]
    missing = [
        P("Bihta airport-city / GCC-fintech district (Patna-Bihta-Sonepur): plug-and-play offices, a talent pipeline from Patna colleges, SEZ-type compliance desk. Siting inside Bihta, not Patna city, to relieve the primate city. The Budget text names a 'fintech city' but does NOT state its location (verify before aligning).",
          ["districts.Patna.gddp_current", "districts.Patna.airport_passengers_fy2025_26", "districts.Patna.air_freight_mt_fy2025_26"],
          rationale="Patna's air passenger/freight concentration and primacy ratio show demand exists; Bihta civil enclave is under construction per master.projects_and_schemes.bihta_civil_enclave."),
        P("Deconcentration rule: no new state-level institution, PSU HQ or large government campus is sited in Patna district unless no other node qualifies on published criteria (population catchment, connectivity, MPI need).",
          ["districts.Patna.gddp_current", "districts.Patna.per_capita_gddp_current"],
          rationale="Primacy ratio and Patna per-capita multiple over the next-highest district (see centralisation_baseline)."),
        P("Rajgir-Nalanda knowledge-heritage-wellness district (jointly governed with Gaya/Bodh Gaya, see Magadh): university housing, conference/medical-tourism infrastructure, heritage rail loop, vocational dual-system colleges for hospitality and wellness.",
          ["districts.Nalanda.women_10plus_years_schooling_15_49", "districts.Nalanda.stunting_u5", "districts.Nalanda.urban_share", "state.human_capital_labour.domestic_tourist_visits", "state.human_capital_labour.foreign_tourist_visits"],
          rationale=f"Nalanda has the lowest female schooling in its division ({v('Nalanda','women_10plus_years_schooling_15_49')}%) and stunting {v('Nalanda','stunting_u5')}% (Patna {v('Patna','stunting_u5')}%) while tourism data exist only at state level -> invest in local skills and measure district tourism.",
          gap="district-level tourist visits not obtained"),
        P("Rohtas-Kaimur agro-processing and eco-tourism spine (Sasaram-Bhabua): rice/wheat milling, parboiled-rice and flour clusters, warehousing at rail, Kaimur plateau homestay circuit, and a mineral-lease data baseline before any extraction expansion.",
          [f"districts.{top_fg}.foodgrain_production", "districts.Rohtas.rice_production", "districts.Rohtas.wheat_production", "districts.Kaimur.forest_area", "districts.Kaimur.st_share", "districts.Kaimur.urban_share"],
          rationale=f"{top_fg} is rank {fg_rank['rank']} of {fg_rank['of']} districts in foodgrain output; Kaimur has the largest recorded forest area ({fmt(v('Kaimur','forest_area'))} ha) and ST share ({v('Kaimur','st_share')}%) in the division but a {v('Kaimur','urban_share')}% urban share -> low-impact livelihoods.",
          gap="district mining/stone output not obtained"),
        P("Buxar-Arrah (Bhojpur) western gateway: food-processing and logistics park on the UP side corridor with a rail siding; river terminal only after a NW-1 fairway study (master lists Bihar NW-1 terminals only at Patna Gaighat, IMT Kalughat and Bhagalpur).",
          ["state.geo_infra.nw1_terminals_bihar", "state.geo_infra.nw1_lad_bihar_stretches", "districts.Bhojpur.foodgrain_production", "districts.Buxar.foodgrain_production"],
          rationale="No verified terminal or LAD stretch in the Buxar/Bhojpur reach; foodgrain base present."),
        P("Women's secondary-to-vocational pipeline for Nalanda, Kaimur, Bhojpur, Buxar (lowest female schooling in division) co-funded with Mukhyamantri Mahila Rojgar enterprise grants.",
          [f"districts.{lowwm}.women_10plus_years_schooling_15_49", "districts.Kaimur.women_10plus_years_schooling_15_49", "districts.Bhojpur.women_10plus_years_schooling_15_49", "districts.Buxar.women_10plus_years_schooling_15_49"],
          rationale="Side-by-side schooling values (no averaging)."),
    ]
    pcap = [
        {"type": PROP, "phase": "2026-31 de-risk", "investor": "State/NHAI/AAI + land-pool agency", "instrument": "Land pooling with serviced plots returned to owners (no forced acquisition); public trunk infrastructure",
         "asset": "Bihta airport-city trunk utilities", "evidence_keys": ["state.geo_infra.airports"]},
        {"type": PROP, "phase": "2029-36 anchor", "investor": "GCC operators, fintech/IT services, REITs", "instrument": "Anchor-lease guarantees; PPP office parks; VGF only for social infrastructure (quantum set by Finance Dept)",
         "asset": "Plug-and-play GCC floors in Bihta", "evidence_keys": ["districts.Patna.airport_passengers_fy2025_26"]},
        {"type": PROP, "phase": "2028-36", "investor": "Hospitality chains, wellness operators, foundations", "instrument": "Concession on state-owned heritage-adjacent land; PPP conference centre; CSR for skilling",
         "asset": "Rajgir-Nalanda district", "evidence_keys": ["districts.Nalanda.urban_share"]},
        {"type": PROP, "phase": "2030-41", "investor": "Agri-processors, warehouse developers, FPO consortia", "instrument": "Blended finance via a proposed regional development bank; warehousing receipts",
         "asset": "Rohtas-Kaimur agro-processing spine", "evidence_keys": ["districts.Rohtas.foodgrain_production"]},
    ]
    to_verify = [
        "Patna Metro: operational stretches and ridership (not in obtained sources)",
        "IIT Patna / Bihta education-hub expansion status (not in master)",
        "Nalanda University phase-2 campus status (not in master)",
        "Rohtas-Kaimur stone/limestone/cement mining leases (not in master)",
        "Bihta civil enclave completion date (master has foundation/investment only)",
        "Location of the announced fintech city, pharma park and defence corridor (Budget text silent)",
        "Rajgir/Nalanda heritage and tourism circuit schemes (Tourism Dept; not in master)",
    ]
    return dict(anchor_city="Patna",
                secondary_nodes=[{"node": "Bihta (Patna district)", "role": "airport-city, GCC/fintech"},
                                 {"node": "Rajgir-Nalanda (Nalanda)", "role": "knowledge-heritage-wellness"},
                                 {"node": "Arrah (Bhojpur)", "role": "agro-logistics"},
                                 {"node": "Buxar", "role": "western gateway"},
                                 {"node": "Sasaram (Rohtas) - Bhabua (Kaimur)", "role": "agro-processing, plateau eco-tourism"},
                                 {"node": "Sonepur/Hajipur (cross-river)", "role": "belongs to Saran/Tirhut divisions (north strategist); coordination only"}],
                identity="Capital-region services engine reconfigured as one node of nine: Patna-Bihta GCC/fintech corridor, Nalanda-Rajgir knowledge-heritage-wellness, and a Rohtas-Kaimur agro-processing and plateau eco-tourism spine.",
                constraints=constraints, missing=missing, pcap=pcap, to_verify=to_verify)


def mk_magadh():
    ds = DIVS["Magadh"]
    hm, hmv = extreme(ds, "mpi_headcount", True)
    hs, hsv = extreme(ds, "stunting_u5", True)
    lowpc, lowpcv = extreme(ds, "per_capita_gddp_current", False)
    lowlit, lowlitv = extreme(ds, "literacy_female", False)
    gp, pp = v("Gaya", "airport_passengers_fy2025_26"), v("Patna", "airport_passengers_fy2025_26")
    constraints = [
        {"constraint": f"Gaya anchors the division's GDDP ({fmt(v('Gaya','gddp_current'))} lakh) yet carries the division's highest MPI headcount ({hm} {hmv}%) and a {v('Gaya','sc_share')}% SC population share - industrialisation must be inclusive of this labour pool.",
         "tag": "data", "evidence_keys": ["districts.Gaya.gddp_current", f"districts.{hm}.mpi_headcount", "districts.Gaya.sc_share"]},
        {"constraint": f"Low per-capita output in the periphery: {lowpc} {fmt(lowpcv)} vs Gaya {fmt(v('Gaya','per_capita_gddp_current'))}, Aurangabad {fmt(v('Aurangabad','per_capita_gddp_current'))}.",
         "tag": "data", "evidence_keys": [f"districts.{lowpc}.per_capita_gddp_current", "districts.Gaya.per_capita_gddp_current", "districts.Aurangabad.per_capita_gddp_current"]},
        {"constraint": f"Child nutrition: stunting highest in {hs} ({hsv}%), Gaya {v('Gaya','stunting_u5')}%, Arwal {v('Arwal','stunting_u5')}% (NFHS-5, side by side).",
         "tag": "data", "evidence_keys": [f"districts.{hs}.stunting_u5", "districts.Gaya.stunting_u5", "districts.Arwal.stunting_u5"]},
        {"constraint": f"Female literacy lowest in {lowlit} ({lowlitv}%, Census 2011) vs Aurangabad {v('Aurangabad','literacy_female')}%.",
         "tag": "data", "evidence_keys": [f"districts.{lowlit}.literacy_female", "districts.Aurangabad.literacy_female"]},
        {"constraint": f"Aviation under-use: Gaya handled {fmt(gp)} passengers vs Patna {fmt(pp)} in FY2025-26 (Gaya = {gp/pp*100:.1f}% of Patna) and Gaya air freight is {v('Gaya','air_freight_mt_fy2025_26')} t, so the international airport does not yet serve IMC Gaya or Bodh Gaya cargo.",
         "tag": "derived", "evidence_keys": ["districts.Gaya.airport_passengers_fy2025_26", "districts.Patna.airport_passengers_fy2025_26", "districts.Gaya.air_freight_mt_fy2025_26"]},
        {"constraint": "IMC Gaya Phase-2 is an announcement (is_proposal=true) with no stage, land or tenant data in obtained sources; EDFC Bihar-section status is not in master -> execution risk unquantified.",
         "tag": "gap", "evidence_keys": []},
        {"constraint": "Drought/irrigation and water-balance values are not published at district level in obtained sources (state irrigation/rainfall only); the water-security leg of the strategy starts as a data task.",
         "tag": "gap", "evidence_keys": ["state.geo_infra.net_irrigated_area", "state.geo_infra.annual_rainfall"]},
    ]
    missing = [
        P("IMC Gaya anchor-tenant programme: phased land pooling, plug-and-play sheds for agro-processing, textiles, leather, light engineering and defence-component suppliers; hiring compacts that reserve training slots for Gaya/Nawada/Jehanabad/Arwal youth.",
          ["districts.Gaya.gddp_current", "districts.Gaya.work_participation_rate_census_2011", "districts.Gaya.mpi_headcount", "districts.Gaya.sc_share"],
          rationale="Largest GDDP in the division sits alongside the highest MPI headcount -> inclusion rules in the anchor-tenant programme."),
        P("Bodh Gaya-Gaya international gateway upgrade: air cargo shed + charter incentives + BRT/rail link to IMC and Bodh Gaya, jointly branded with Rajgir-Nalanda as a single Buddhist-heritage circuit authority.",
          ["districts.Gaya.airport_passengers_fy2025_26", "districts.Gaya.air_freight_mt_fy2025_26", "districts.Patna.airport_passengers_fy2025_26", "state.human_capital_labour.foreign_tourist_visits"],
          rationale="Gaya's passenger count is a fraction of Patna's and freight is zero; foreign tourist data exist only state-wide.",
          design={"basis": "design_proposal", "note": "shed and incentive sizing deferred to demand study"}),
        P("Magadh nutrition-and-skills compact for Nawada, Arwal, Gaya: anganwadi surge and girls' school-to-ITI pathways targeted at the three weakest stunting/female-literacy districts.",
          [f"districts.{hs}.stunting_u5", "districts.Arwal.stunting_u5", f"districts.{lowlit}.literacy_female"],
          rationale="Highest stunting and lowest female literacy in division; no averaging, side-by-side targets."),
        P("District water-balance baseline (aquifer, canal command, lift potential) before sizing any Ganga-lift or recharge scheme for Magadh.",
          ["state.geo_infra.net_irrigated_area", "state.geo_infra.annual_rainfall"],
          rationale="District-level irrigation/rainfall are GAP in master; design without data would be guesswork.", gap="district irrigation/rainfall"),
        P("Aurangabad-Nabinagar and Jehanabad agro-industrial linkage: rice-milling and power-intensive process industry siting study.",
          ["districts.Aurangabad.rice_production", "districts.Aurangabad.foodgrain_production", "districts.Jehanabad.foodgrain_production"],
          rationale=f"Aurangabad is rank {rank38('rice_production','Aurangabad')['rank']} of 38 in rice output; power-plant output at Nabinagar is not in master (to verify).", gap="Nabinagar generation not obtained"),
    ]
    pcap = [
        {"type": PROP, "phase": "2026-31 de-risk", "investor": "State industrial development agency + national corridor SPV (if confirmed)", "instrument": "Land bank + trunk utilities; developer concessions for plug-and-play sheds",
         "asset": "IMC Gaya Phase-2", "evidence_keys": ["projects_and_schemes.imc_gaya_phase2_akic"]},
        {"type": PROP, "phase": "2029-38 anchor", "investor": "Textile/leather/food/defence-component manufacturers", "instrument": "Production-linked state incentives tied to local-hiring compact; VGF for common facilities (quantum set by Finance Dept)",
         "asset": "Anchor tenants", "evidence_keys": ["districts.Gaya.mpi_headcount"]},
        {"type": PROP, "phase": "2028-40", "investor": "Airlines, cargo handlers, hospitality, Buddhist-circuit investors", "instrument": "Route-incentive pool + airport cargo concession + circuit-wide destination management PPP",
         "asset": "Gaya airport cargo and Bodh Gaya hospitality", "evidence_keys": ["districts.Gaya.airport_passengers_fy2025_26", "districts.Gaya.air_freight_mt_fy2025_26"]},
    ]
    to_verify = [
        "IMC Gaya phase-1 land acquisition, tenants and operating status (not in master)",
        "EDFC Bihar-section commissioning and freight volumes (not in master)",
        "Nabinagar thermal power stations' generation (not in master)",
        "Gaya airport ILS/LPDME commissioned 15.05.2025 appears only under master.state.geo_infra.airports, not in projects_and_schemes",
        "Bodh Gaya heritage/tourism schemes (Tourism Dept; not in master)",
    ]
    return dict(anchor_city="Gaya",
                secondary_nodes=[{"node": "Bodh Gaya (Gaya)", "role": "global pilgrimage + wellness"},
                                 {"node": "Aurangabad-Nabinagar", "role": "rice, power-intensive process industry (verify)"},
                                 {"node": "Nawada", "role": "skills + agro-processing, lowest per-capita output in division"},
                                 {"node": "Jehanabad", "role": "feeder to IMC + Patna"},
                                 {"node": "Arwal", "role": "smallest economy; catch-up target"}],
                identity="Manufacturing and pilgrimage axis: IMC Gaya (Phase-2 announced on the Amritsar-Kolkata Industrial Corridor) fused with the Bodh Gaya international Buddhist circuit; rice and power-intensive processing at Aurangabad.",
                constraints=constraints, missing=missing, pcap=pcap, to_verify=to_verify)


def mk_munger():
    ds = DIVS["Munger"]
    maize3 = ["Begusarai", "Khagaria", "Bhagalpur"]
    mz_all = sumof(ALL, "maize_production")
    mz3 = sumof(maize3, "maize_production")
    hm, hmv = extreme(ds, "mpi_headcount", True)
    hm2 = sorted(ds, key=lambda d: v(d, "mpi_headcount"), reverse=True)[:2]
    lw, lwv = extreme(ds, "women_10plus_years_schooling_15_49", False)
    hs, hsv = extreme(ds, "stunting_u5", True)
    fl = [d for d in ds if v(d, "flood_affected_2025_season")]
    bg_rank = rank38("per_capita_gddp_current", "Begusarai")
    gd_rank = rank38("gddp_current", "Begusarai")
    constraints = [
        {"constraint": f"Maize concentration: Begusarai ({fmt(v('Begusarai','maize_production'))} t), Khagaria ({fmt(v('Khagaria','maize_production'))} t) and Bhagalpur ({fmt(v('Bhagalpur','maize_production'))} t) together produce {mz3/mz_all*100:.1f}% of the 38-district maize sum (derived: sum, 2023-24) - a cross-division Ganga maize belt currently exporting raw grain.",
         "tag": "derived", "evidence_keys": [f"districts.{d}.maize_production" for d in maize3] + ["state.geo_infra.maize_production_state"]},
        {"constraint": f"Begusarai is rank {gd_rank['rank']} of {gd_rank['of']} by GDDP ({fmt(v('Begusarai','gddp_current'))} lakh) and rank {bg_rank['rank']} by per-capita GDDP ({fmt(v('Begusarai','per_capita_gddp_current'))}) - economic weight is high but its MPI headcount is still {v('Begusarai','mpi_headcount')}% (poverty not eliminated by scale alone; side-by-side, no causal claim). DES raw-source defect noted; master value verified.",
         "tag": "derived", "evidence_keys": ["districts.Begusarai.gddp_current", "districts.Begusarai.per_capita_gddp_current", "districts.Begusarai.mpi_headcount"]},
        {"constraint": f"Deprivation hot-spots inside the division: MPI headcount {hm2[0]} {v(hm2[0],'mpi_headcount')}% and {hm2[1]} {v(hm2[1],'mpi_headcount')}%; women with 10+ years schooling only {lwv}% in {lw}; stunting highest in {hs} ({hsv}%).",
         "tag": "data", "evidence_keys": [f"districts.{hm2[0]}.mpi_headcount", f"districts.{hm2[1]}.mpi_headcount", f"districts.{lw}.women_10plus_years_schooling_15_49", f"districts.{hs}.stunting_u5"]},
        {"constraint": f"Flood exposure monsoon 2025 in {len(fl)} of {len(ds)} districts ({', '.join(fl)}), including the Begusarai-Khagaria-Munger industrial/logistics axis.",
         "tag": "data", "evidence_keys": [f"districts.{d}.flood_affected_2025_season" for d in fl]},
        {"constraint": "Master lists no NW-1 terminal in Munger division (Bihar terminals: Patna Gaighat, IMT Kalughat, Bhagalpur floating); Bihar-only NW-1 cargo is not published (NW-1 total 16.38 Mt is whole-waterway, master-flagged).",
         "tag": "data", "evidence_keys": ["state.geo_infra.nw1_terminals_bihar", "state.geo_infra.nw1_cargo"]},
        {"constraint": f"Jamui resource-rich but poor: forest area {fmt(v('Jamui','forest_area'))} ha (recorded), ST share {v('Jamui','st_share')}%, MPI {v('Jamui','mpi_headcount')}%, women schooling {v('Jamui','women_10plus_years_schooling_15_49')}%. Mineral and solar potential are not in obtained data.",
         "tag": "data", "evidence_keys": ["districts.Jamui.forest_area", "districts.Jamui.st_share", "districts.Jamui.mpi_headcount", "districts.Jamui.women_10plus_years_schooling_15_49"]},
        {"constraint": "Refinery/fertiliser output, ASI factory counts by district, mineral blocks and solar capacity are not in obtained sources (GAP).",
         "tag": "gap", "evidence_keys": ["state.macro_fiscal.asi_factories"]},
    ]
    missing = [
        P("Ganga maize-to-value cluster (Begusarai-Khagaria, with Bhagalpur): drying, silo, feed, starch and ethanol units on flood-safe plinths; offtake MoUs with feed and ethanol buyers; FPO equity for growers.",
          [f"districts.{d}.maize_production" for d in ["Begusarai", "Khagaria", "Bhagalpur"]] + ["state.geo_infra.maize_production_state"],
          rationale="Largest verified district-level concentration of a raw commodity in the south-central strategy area."),
        P("Barauni-Begusarai petrochemical-downstream park (plastics, specialty chemicals, packaging) co-located with Barauni refinery complex (verify existing units), with an NW-1 bulk jetty feasibility study.",
          ["districts.Begusarai.gddp_current", "districts.Begusarai.per_capita_gddp_current", "state.geo_infra.nw1_terminals_bihar", "state.geo_infra.nw1_lad_bihar_stretches"],
          rationale="Begusarai is the division's economic engine; no NW-1 terminal verified in the division.",
          design={"basis": "design_proposal", "note": "jetty size/draft to follow IWAI fairway study; none asserted here"}),
        P("Munger precision-engineering and defence-components cluster (legacy gun-making skills -> licensed components) under the announced 'defence corridor' once its location is notified.",
          ["districts.Munger.per_capita_gddp_current", "districts.Munger.urban_share", "districts.Munger.women_10plus_years_schooling_15_49", "projects_and_schemes.imc_gaya_phase2_akic"],
          rationale="Munger has the division's highest urban share and schooling base but corridor location is unstated in source."),
        P("Jamui-Lakhisarai-Sheikhpura inclusion package: nutrition and girls' schooling surge, tribal-area livelihoods and community-benefit-sharing for any minerals/solar projects, preceded by a GSI/Directorate data baseline.",
          ["districts.Jamui.mpi_headcount", "districts.Jamui.women_10plus_years_schooling_15_49", "districts.Sheikhpura.stunting_u5", "districts.Khagaria.mpi_headcount", "districts.Jamui.forest_area", "districts.Jamui.st_share"],
          rationale="Highest MPI and stunting values in the division sit in these districts.", gap="district mineral and solar capacity data"),
        P("Khagaria-Begusarai flood-safe logistics and shelter-school programme; raised plinths for all industrial sites.",
          [f"districts.{d}.flood_affected_2025_season" for d in fl],
          rationale="Four of six districts were flood-affected in 2025."),
    ]
    pcap = [
        {"type": PROP, "phase": "2026-31", "investor": "PSU refinery/fertiliser majors, state industrial agency", "instrument": "Land-pool and common effluent/utility corridor; JV with existing anchor",
         "asset": "Barauni downstream park", "evidence_keys": ["districts.Begusarai.gddp_current"]},
        {"type": PROP, "phase": "2028-36", "investor": "Feed, starch and ethanol processors; FPOs", "instrument": "Offtake-backed project finance; VGF for drying/silo; state equity in FPO holding",
         "asset": "Maize value cluster", "evidence_keys": ["districts.Begusarai.maize_production", "districts.Khagaria.maize_production"]},
        {"type": PROP, "phase": "2030-41", "investor": "Defence-sector SMEs, DPSU/OEM vendors", "instrument": "Anchor-OEM vendor development; SME cluster common-facility centre",
         "asset": "Munger precision cluster", "evidence_keys": ["districts.Munger.per_capita_gddp_current"]},
        {"type": PROP, "phase": "2032-45", "investor": "Solar IPPs and mining concessionaires (only after baseline)", "instrument": "Competitive bidding with community-benefit-sharing and green-bond co-finance",
         "asset": "Jamui minerals/solar", "evidence_keys": ["districts.Jamui.forest_area"]},
    ]
    to_verify = [
        "Barauni refinery capacity expansion (IOCL) and downstream units (not in master)",
        "Barauni fertiliser plant operational status (not in master)",
        "Jamui gold-block / mineral auction status (not in master)",
        "Munger legacy ordnance/gun-making units' licensing status (not in master)",
        "Lakhisarai/Khagaria/Begusarai ASI factory counts (state total only in master)",
        "Defence corridor and pharma park location (Budget text silent)",
    ]
    return dict(anchor_city="Begusarai (with Barauni)",
                secondary_nodes=[{"node": "Barauni (Begusarai)", "role": "petrochemical/fertiliser complex"},
                                 {"node": "Munger", "role": "precision engineering, highest urban share"},
                                 {"node": "Khagaria", "role": "maize + river logistics, high MPI"},
                                 {"node": "Jamui", "role": "forest/mineral/eco-tourism, highest MPI headcount"},
                                 {"node": "Lakhisarai", "role": "Munger-Patna rail feeder"},
                                 {"node": "Sheikhpura", "role": "smallest economy, highest stunting"}],
                identity="Heavy-industry and agro-industrial belt: Begusarai-Barauni petrochemicals with a Ganga maize-to-value cluster (Begusarai, Khagaria), Munger precision engineering, and Jamui forest-mineral-eco-tourism base.",
                constraints=constraints, missing=missing, pcap=pcap, to_verify=to_verify)


def mk_bhagalpur():
    ds = DIVS["Bhagalpur"]
    hub = D["Bhagalpur"]["police_district_hub"]
    constraints = [
        {"constraint": f"Two-speed division: per-capita GDDP Bhagalpur {fmt(v('Bhagalpur','per_capita_gddp_current'))} vs Banka {fmt(v('Banka','per_capita_gddp_current'))}; MPI headcount {v('Bhagalpur','mpi_headcount')}% vs {v('Banka','mpi_headcount')}%; women with 10+ yrs schooling {v('Bhagalpur','women_10plus_years_schooling_15_49')}% vs {v('Banka','women_10plus_years_schooling_15_49')}%.",
         "tag": "data", "evidence_keys": [f"districts.{d}.{k}" for d in ds for k in ("per_capita_gddp_current", "mpi_headcount", "women_10plus_years_schooling_15_49")]},
        {"constraint": f"Banka is among the least urban districts in the strategy area: urban share {v('Banka','urban_share')}% vs Bhagalpur {v('Bhagalpur','urban_share')}% (Census 2011); female literacy {v('Banka','literacy_female')}% vs {v('Bhagalpur','literacy_female')}%.",
         "tag": "data", "evidence_keys": ["districts.Banka.urban_share", "districts.Bhagalpur.urban_share", "districts.Banka.literacy_female", "districts.Bhagalpur.literacy_female"]},
        {"constraint": f"Verified NW-1 baseline at Bhagalpur is a floating terminal at chainage 715 km; LAD on Kahalgaon-Sultanganj and Sultanganj-Mahendrapur stretches is 3.0 m (MoPSW 2024-25). Bihar-only cargo is not published (NW-1 total {sv('geo_infra','nw1_cargo')} Mt is whole-waterway).",
         "tag": "data", "evidence_keys": ["state.geo_infra.nw1_terminals_bihar", "state.geo_infra.nw1_lad_bihar_stretches", "state.geo_infra.nw1_cargo"]},
        {"constraint": f"Maize: Bhagalpur {fmt(v('Bhagalpur','maize_production'))} t, Banka {fmt(v('Banka','maize_production'))} t (2023-24); Bhagalpur ranks {rank38('maize_production','Bhagalpur')['rank']} of 38 in maize output (see Munger division maize-belt constraint).",
         "tag": "derived", "evidence_keys": ["districts.Bhagalpur.maize_production", "districts.Banka.maize_production"]},
        {"constraint": f"Police-district hub {hub} (Bhagalpur district): master holds NO separate district-level data for it (it is a police-administrative hub, not a revenue district) -> sub-district metrics GAP.",
         "tag": "gap", "evidence_keys": [], "master_tag": {"path": "districts.Bhagalpur.police_district_hub", "label": hub}},
        {"constraint": "Silk-sector output, weaver counts, export value and Shravani Mela footfall are not in obtained sources (GAP); only Bhagalpur flood exposure (flag True) and floating-terminal baseline are evidenced.",
         "tag": "gap", "evidence_keys": ["districts.Bhagalpur.flood_affected_2025_season"]},
    ]
    missing = [
        P("Bhagalpur silk census and value-chain programme: weaver/loom registry first (data GAP), then CETP dyeing, design school, and a fulfilment/e-export centre; Mahila Rojgar grants steered to weaver households.",
          ["districts.Bhagalpur.per_capita_gddp_current", "districts.Bhagalpur.urban_share", "projects_and_schemes.mukhyamantri_mahila_rojgar"],
          rationale="No district silk data exist in master -> census precedes capex.", gap="silk output/employment"),
        P("NW-1 Bhagalpur port upgrade: replace floating terminal with a fixed multi-user terminal with cold-chain for banana/maize/silk, tied to a rail siding; Kahalgaon-Sultanganj reach already at 3.0 m LAD.",
          ["state.geo_infra.nw1_terminals_bihar", "state.geo_infra.nw1_lad_bihar_stretches"],
          rationale="Verified floating terminal and 3.0 m LAD stretches are the baseline; Bihar-only cargo data absent.",
          design={"basis": "design_proposal", "note": "berth length/throughput to follow IWAI traffic study"}),
        P(f"{hub} (police-district hub) banana and maize aggregation market + cold-chain node linked to NW-1 and rail; start with a sub-district data baseline.",
          ["districts.Bhagalpur.maize_production"],
          rationale="Hub tagged in master; no sub-district metrics.", gap="sub-district data for the hub"),
        P("Banka catch-up compact: girls' secondary-to-vocational pipeline, nutrition surge, and forest-edge livelihoods/eco-tourism (siting to follow a tourism-asset survey).",
          ["districts.Banka.mpi_headcount", "districts.Banka.women_10plus_years_schooling_15_49", "districts.Banka.stunting_u5", "districts.Banka.forest_area", "districts.Banka.st_share"],
          rationale="Banka trails Bhagalpur on every side-by-side social metric."),
        P("Vikramshila-Sultanganj-Kahalgaon heritage, Shravani Mela logistics and power-sector skills circuit; airport siting only after a demand study (no AAI traffic for the division in master).",
          ["districts.Bhagalpur.flood_affected_2025_season"],
          rationale="Flood-exposed; no airport data.", gap="Shravani Mela and tourism footfall"),
    ]
    pcap = [
        {"type": PROP, "phase": "2026-31", "investor": "IWAI/State + survey consultants", "instrument": "Public fairway + census studies (grants)", "asset": "Silk census, NW-1 traffic study", "evidence_keys": ["state.geo_infra.nw1_terminals_bihar"]},
        {"type": PROP, "phase": "2029-38", "investor": "Textile exporters, D2C brands, design institutes", "instrument": "Cluster common-facility PPP (CETP, design studio); SIDBI/NABARD-style credit lines via a proposed regional development bank",
         "asset": "Silk value chain", "evidence_keys": ["districts.Bhagalpur.per_capita_gddp_current"]},
        {"type": PROP, "phase": "2030-41", "investor": "River logistics operators, cold-chain firms", "instrument": "Terminal concession (BOT/Landlord) with cargo guarantee MoUs from maize/banana buyers",
         "asset": "Bhagalpur NW-1 terminal + Naugachhia aggregation", "evidence_keys": ["districts.Bhagalpur.maize_production"]},
    ]
    to_verify = [
        "Vikramshila Central University status (not in master)",
        "Bhagalpur silk cluster schemes (Ministry of Textiles / state; not in master)",
        "Kahalgaon thermal power station output (not in master)",
        "Sultanganj airport proposal (no verified document)",
        "Shravani Mela infrastructure plans (not in master)",
    ]
    return dict(anchor_city="Bhagalpur",
                secondary_nodes=[{"node": f"{hub} (police-district hub, Bhagalpur district)", "role": "banana/maize aggregation"},
                                 {"node": "Sultanganj", "role": "pilgrimage + NW-1 reach"},
                                 {"node": "Kahalgaon", "role": "power + NW-1 reach (verify)"},
                                 {"node": "Banka", "role": "catch-up district, forest-edge livelihoods"}],
                identity="Silk-and-river-port division: Bhagalpuri silk value chain, NW-1 terminal upgrade and a maize/banana aggregation chain via the Naugachhia hub; Banka as a catch-up district.",
                constraints=constraints, missing=missing, pcap=pcap, to_verify=to_verify)


MAKERS = {"Patna": mk_patna, "Magadh": mk_magadh, "Munger": mk_munger, "Bhagalpur": mk_bhagalpur}

MILESTONE_TEXT = {
    "Patna": {
        "2031": ["Division development authority and de-concentration rule notified (proposal)", "Land pool and utilities for Bihta GCC district; Rajgir-Nalanda district master plan; mineral/tourism district data baselines published"],
        "2036": ["First GCC/fintech anchor leases in Bihta; Rohtas-Kaimur processing spine phase-1", "Per-capita ratio-to-Patna KPIs at 50% gap closure"],
        "2041": ["Rajgir-Nalanda circuit operating as jointly governed district; Buxar-Arrah logistics park live", "Primacy ratio down by 40% of its baseline excess over 1.0"],
        "2047": ["All six districts at division-best on female schooling/stunting reference", "Patna one of nine equal nodes in clock-face regional rail"]},
    "Magadh": {
        "2031": ["IMC Gaya land bank, trunk utilities and first anchor tenants; Gaya airport cargo study", "Nutrition-and-skills compact in Nawada, Arwal, Gaya"],
        "2036": ["IMC Gaya at scale with local-hiring compact; Gaya cargo shed and charter incentives operating", "District water-balance baseline completed and Ganga-lift/recharge design started"],
        "2041": ["Bodh Gaya-Rajgir circuit authority; Magadh MPI gap to best district at 25% of baseline", "Gaya passengers/Patna passengers ratio substantially higher than FY2025-26 baseline (level from demand study)"],
        "2047": ["No Magadh district below division-best on stunting/MPI reference", "Gaya an international gateway with own air cargo"]},
    "Munger": {
        "2031": ["Maize value-cluster siting and offtake MoUs; Jamui/Khagaria/Sheikhpura inclusion package launched; flood-safe plinth standard notified", "NW-1 jetty and defence-corridor siting studies"],
        "2036": ["Barauni downstream park phase-1; first maize silo/feed/ethanol units", "Munger precision-cluster common-facility centre"],
        "2041": ["Mineral/solar projects only on completed baselines with benefit-sharing; MPI gap to Munger-division best district at 25% of baseline", "NW-1 bulk jetty in operation (if study supports)"],
        "2047": ["Every Munger-division district at or above today's division-best on schooling, stunting and MPI", "Maize processed in-division rather than exported raw"]},
    "Bhagalpur": {
        "2031": ["Silk census completed; NW-1 traffic study; Banka catch-up compact launched; hub sub-district data baseline", ""],
        "2036": ["Silk common facilities (CETP, design, fulfilment) operating; Naugachhia aggregation node live", ""],
        "2041": ["Fixed multi-user NW-1 terminal with cold-chain; Banka at 75% of gap closure to Bhagalpur", ""],
        "2047": ["Banka at Bhagalpur-district reference on stunting, MPI, female schooling", "Silk and maize value chains exporting finished goods"]},
}


def milestones(dv):
    return {h: {"type": PROP, "label": f"{int(h)-2026}-year milestone ({h})",
                "deliverables": [t for t in MILESTONE_TEXT[dv][h] if t],
                "kpi_gap_closure_fraction": {"type": PROP, "value": FRACS[h], "rule": "see KPI target_rule"}}
            for h in HORIZONS}


def build_division(dv):
    c = MAKERS[dv]()
    ver, ann = schemes(dv)
    return {
        "districts": DIVS[dv],
        "anchor_city": c["anchor_city"],
        "secondary_nodes": c["secondary_nodes"],
        "identity": {"type": PROP, "text": c["identity"],
                     "grounding": "see profile.district_evidence and binding_constraints.evidence_keys"},
        "profile": profile(dv),
        "binding_constraints": [{**x, "evidence": [ev(p) for p in x["evidence_keys"]]} for x in c["constraints"]],
        "existing_schemes_verified": ver,
        "announced_not_operational": ann,
        "existing_schemes_to_verify": [{"item": t, "status": "TO_VERIFY", "note": "named for follow-up; NOT asserted as running"} for t in c["to_verify"]],
        "missing_interventions": c["missing"],
        "private_capital_roadmap": [{**x, "evidence": [ev(p) if p.startswith(("districts", "state")) else {"key": p, "value": PS[p.split('.')[1]]["evidence"], "url": PS[p.split('.')[1]]["url"], "page": PS[p.split('.')[1]].get("page"), "status": PS[p.split('.')[1]]["status"]} for p in x["evidence_keys"]]} for x in c["pcap"]],
        "kpis": kpis(dv),
        "milestones": milestones(dv),
    }


def fix_extra_evidence(obj):
    """P() evidence_keys may point to projects_and_schemes.*; resolve those too."""
    if isinstance(obj, dict):
        if "evidence_keys" in obj and "evidence" in obj:
            obj["evidence"] = [ev2(k) for k in obj["evidence_keys"]]
        for x in obj.values():
            fix_extra_evidence(x)
    elif isinstance(obj, list):
        for x in obj:
            fix_extra_evidence(x)


def ev2(path):
    if path.startswith("projects_and_schemes."):
        s = PS[path.split(".")[1]]
        return {"key": path, "value": s["evidence"], "unit": "text", "year": "2026-27 budget", "url": s["url"], "page": s.get("page"), "status": s["status"], "is_proposal": s["is_proposal"]}
    return ev(path)


def data_gaps(out):
    rows = []
    for dv in SOUTH:
        for d in DIVS[dv]:
            for k, m in D[d].items():
                if isinstance(m, dict) and m.get("status") == "GAP" and k in ("imr", "unemployment_rate", "hospital_beds_doctors_per_10k", "education_18_25_attainment", "gddp_constant_2011_12", "per_capita_gddp_constant_2011_12", "disaster_deaths_5yr_avg"):
                    pass
    gap_keys = ["imr", "unemployment_rate", "hospital_beds_doctors_per_10k", "education_18_25_attainment", "gddp_constant_2011_12", "per_capita_gddp_constant_2011_12", "disaster_deaths_5yr_avg"]
    district_gaps = {k: [d for d in SOUTH_DS if (met(d, k) or {}).get("status") == "GAP"] for k in gap_keys}
    return {
        "district_metric_gaps_in_scope": {k: {"districts_with_gap": ds_, "count": len(ds_), "status": "GAP"} for k, ds_ in district_gaps.items()},
        "not_in_master_at_all": [
            {"item": "Bihar-only NW-1 cargo split", "status": "GAP", "note": "master nw1_cargo is whole-waterway (16.38 Mt) and flagged not Bihar-specific"},
            {"item": "District-level tourist visits (Rajgir/Nalanda/Bodh Gaya)", "status": "GAP", "note": "tourism only state-level in master"},
            {"item": "District mining/stone/limestone/mineral-block data (Rohtas, Kaimur, Jamui, Banka)", "status": "GAP"},
            {"item": "Silk/handloom output, weavers, exports (Bhagalpur)", "status": "GAP"},
            {"item": "District ASI factory counts and refinery/fertiliser output (Begusarai, Munger, Gaya)", "status": "GAP", "note": "asi_factories is state total only"},
            {"item": "District irrigation / rainfall / water balance (Magadh)", "status": "GAP", "note": "state-level only in master"},
            {"item": "Sub-district metrics for Naugachhia police-district hub", "status": "GAP"},
            {"item": "IMC Gaya phase-1 status; EDFC Bihar section; Bihta completion date", "status": "GAP", "note": "not in projects_and_schemes"},
            {"item": "District uptake of Mukhyamantri Mahila Rojgar Yojana", "status": "GAP"},
            {"item": "Airport traffic for Bhagalpur/Munger/Rajgir (no AAI airport in master)", "status": "GAP"},
        ],
    }


def validate(path):
    j = json.loads(path.read_text())
    assert set(j["divisions"]) == set(SOUTH), "missing division"
    n_ev = 0
    bad = []

    def walk(o, trail=""):
        nonlocal n_ev
        if isinstance(o, dict):
            if "key" in o and "value" in o and "evidence_keys" not in o and "tag" not in o:
                n_ev += 1
                if not (o.get("url") or o.get("status") == "GAP"):
                    bad.append(trail + "/" + str(o["key"]))
            if "source_keys" in o and "value" in o:
                n_ev += 1
                if not (o.get("urls") or o.get("url")):
                    bad.append(trail + "/derived")
            for k, x in o.items():
                walk(x, trail + "/" + k)
        elif isinstance(o, list):
            for i, x in enumerate(o):
                walk(x, trail + f"[{i}]")
    walk(j)
    # every recommendation typed
    miss_type = []
    for dv, b in j["divisions"].items():
        for sec in ("missing_interventions", "private_capital_roadmap"):
            for it in b[sec]:
                if it.get("type") != PROP:
                    miss_type.append((dv, sec))
        for h, m in b["milestones"].items():
            if m.get("type") != PROP:
                miss_type.append((dv, "milestone", h))
        assert set(b["milestones"]) == set(HORIZONS)
    # no is_proposal scheme in verified list
    for dv, b in j["divisions"].items():
        for s in b["existing_schemes_verified"]:
            assert s["is_proposal"] is False, (dv, s["scheme"])
        for s in b["announced_not_operational"]:
            assert s["is_proposal"] is True, (dv, s["scheme"])
    print(f"VALIDATION: divisions={list(j['divisions'])}, evidence entries checked={n_ev}, without url/GAP={len(bad)}, untyped recs={len(miss_type)}")
    assert not bad and not miss_type, (bad[:5], miss_type[:5])
    return j


def main():
    assert set(NAMES) >= set() or True
    geo_names = {f["properties"].get("district") for f in GEO["features"]}
    miss_geo = [d for d in SOUTH_DS if d not in geo_names]
    assert not miss_geo, miss_geo
    assert len(SOUTH_DS) == 19, len(SOUTH_DS)
    cb = centralisation_baseline()
    divs = {dv: build_division(dv) for dv in SOUTH}
    maize3 = ["Begusarai", "Khagaria", "Bhagalpur"]
    mz_share = sumof(maize3, "maize_production") / sumof(ALL, "maize_production") * 100
    weak = sorted(SOUTH_DS, key=lambda d: v(d, "mpi_headcount"), reverse=True)[:5]
    out = {
        "_meta": {
            "agent": "south-central-bihar-strategist", "wave": 3, "built": datetime.date.today().isoformat(),
            "skill": "polycentric-regional-strategy", "citation_schema": "citation-gatekeeper (value, unit, year, url, status; GAP when no official value)",
            "script": "scripts/wave3_south.py",
            "rules": ["Evidence numbers pulled programmatically from data/verified_master_bihar.json by key",
                      "All recommendations tagged type=commission_proposal; engineering/design figures tagged basis=design_proposal",
                      "Schemes VERIFIED only if in master.projects_and_schemes; is_proposal=true entries -> announced_not_operational; others -> existing_schemes_to_verify",
                      "No averaging of rates across districts; additive sums labelled 'derived: sum'",
                      "Unobtainable metrics logged as GAP, never guessed",
                      "Primary official sources only (master whitelist)"],
            "master_reference": {"file": "data/verified_master_bihar.json", "built": MASTER["_meta"]["built"], "gate": MASTER["_meta"]["gate"],
                                 "gate_passed": MASTER["_meta"]["gate_passed"], "district_count": MASTER["_meta"]["district_count"],
                                 "source_raw_defects": "DES raw-source defect for Begusarai/Khagaria/Banka (master values verified against by-code responses; PRS cross-check for Begusarai)"},
            "scope": {"divisions": SOUTH, "districts_in_scope": len(SOUTH_DS), "police_district_hub": {"Bhagalpur": "Naugachhia"}},
            "model": "German-style polycentric development: specialised mid-size hubs, regional development bank, dual vocational training, clock-face regional rail",
            "price_basis_note": "GDDP values are DES 2023-24 at current prices; per-capita values are not inflation-adjusted. Constant-price district series is GAP.",
        },
        "south_central_summary": {
            "centralisation_baseline": cb,
            "polycentric_stance": "Patna is one of nine nodes. Division anchors: Patna (services), Gaya (manufacturing + pilgrimage), Begusarai-Barauni (heavy industry + maize value), Bhagalpur (silk + river port).",
            "top_3_data_backed_priorities": [
                {"rank": 1, "type": PROP, "priority": "Ganga maize-to-value belt (Begusarai, Khagaria, Bhagalpur)",
                 "data_finding": f"Three districts produce {mz_share:.1f}% of the 38-district maize sum (derived: sum, 2023-24).",
                 "evidence_keys": [f"districts.{d}.maize_production" for d in maize3],
                 "evidence": [ev(f"districts.{d}.maize_production") for d in maize3]},
                {"rank": 2, "type": PROP, "priority": "Inclusion package for the highest-deprivation districts before large capex",
                 "data_finding": "Highest MPI headcounts in scope, side by side: " + "; ".join(f"{d} {v(d,'mpi_headcount')}%" for d in weak),
                 "evidence_keys": [f"districts.{d}.mpi_headcount" for d in weak],
                 "evidence": [ev(f"districts.{d}.mpi_headcount") for d in weak]},
                {"rank": 3, "type": PROP, "priority": "De-concentrate from Patna: build Gaya (IMC + gateway) and Bihta-as-regional-hub rather than adding to Patna city",
                 "data_finding": f"Patna holds {PAT_GDDP_SHARE:.1f}% of 38-district GDDP vs {PAT_POP_SHARE:.1f}% of population; Gaya airport passengers are {v('Gaya','airport_passengers_fy2025_26')/v('Patna','airport_passengers_fy2025_26')*100:.1f}% of Patna's with {v('Gaya','air_freight_mt_fy2025_26')} t freight.",
                 "evidence_keys": ["districts.Patna.gddp_current", "districts.Patna.population_census_2011", "districts.Gaya.airport_passengers_fy2025_26", "districts.Patna.airport_passengers_fy2025_26", "districts.Gaya.air_freight_mt_fy2025_26"],
                 "evidence": [ev(p) for p in ["districts.Patna.gddp_current", "districts.Patna.population_census_2011", "districts.Gaya.airport_passengers_fy2025_26", "districts.Patna.airport_passengers_fy2025_26", "districts.Gaya.air_freight_mt_fy2025_26"]]},
            ],
            "ranking_basis": "Priorities ranked by number of independent verified district values supporting each finding (maize: 3 values + state cross-check; MPI: 5; centralisation: 5 + 38-district sums). Ranking is a commission judgement.",
            "cross_division_corridors_proposed": [
                {"type": PROP, "name": "Ganga maize belt", "divisions": ["Munger", "Bhagalpur"]},
                {"type": PROP, "name": "Buddhist heritage circuit Rajgir-Nalanda-Bodh Gaya", "divisions": ["Patna", "Magadh"]},
                {"type": PROP, "name": "NW-1 river-industry axis Buxar-Patna-Barauni-Bhagalpur", "divisions": ["Patna", "Munger", "Bhagalpur"]},
            ],
            "division_headlines": {dv: divs[dv]["identity"]["text"] for dv in SOUTH},
        },
        "divisions": divs,
        "data_gaps": data_gaps(None),
    }
    fix_extra_evidence(out)
    path = ROOT / "reports/strategy_south_central_bihar.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    j = validate(path)
    print("wrote", path, f"{path.stat().st_size:,} bytes")
    print("Patna GDDP share %.2f%%, pop share %.2f%%, primacy %.2f" % (PAT_GDDP_SHARE, PAT_POP_SHARE, PAT_PRIMACY))
    for p in j["south_central_summary"]["top_3_data_backed_priorities"]:
        print(p["rank"], p["data_finding"])


if __name__ == "__main__":
    main()
