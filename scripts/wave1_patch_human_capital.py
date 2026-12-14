#!/usr/bin/env python3
"""Idempotent patch for data/human_capital_labour.json (safe to re-run after wave1_build.py).
1. Re-source Census-2011 district fields from ORGI PCA (data/raw_extracted/census2011_pca_bihar.json)
2. Add UDISE+ 2024-25 state metrics (gapfill_2026.json > udise_2024_25) with India comparators
3. Normalise unemployment denominators; (re)assert explicit GAP entries
4. Update _meta
No value is interpolated or apportioned from state to district."""
import json, copy
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/human_capital_labour.json"
RAW = ROOT / "data/raw_extracted"
SCRIPT = "scripts/wave1_patch_human_capital.py"

ORGI = "Office of the Registrar General & Census Commissioner, India"
CDOC = "Census 2011 Primary Census Abstract (district)"
XLS = "(PCA district workbook 2011-IndiaStateDist-0000.xlsx; no page numbers - spreadsheet)"

doc = json.load(open(OUT))
census = {r["district"]: r for r in json.load(open(RAW / "census2011_pca_bihar.json"))}
des_raw = {r["district"]: r for r in json.load(open(RAW / "des_districts_clean.json"))}
canon = json.load(open(ROOT / "data/district_names.json"))["districts"]
assert set(canon) == set(doc["districts"]) and len(canon) == 38, "district key mismatch"
assert set(canon) <= set(census), "census missing districts: %s" % (set(canon) - set(census))
changes = []


def cm(r, key, value, unit, denom, scope, **extra):
    m = {"value": value, "unit": unit, "year": "2011", "denominator": denom,
         "source_org": ORGI, "document": CDOC, "url": r["url"], "page": None,
         "status": "VERIFIED" if scope == "district" else "STATE_OR_REGION_ONLY",
         "source_file": "data/raw_extracted/census2011_pca_bihar.json", "table_note": XLS}
    if scope != "district":
        m["granularity"] = "state (Bihar)"
    m.update(extra)
    return m


def census_block(r, scope):
    who = "district" if scope == "district" else "Bihar"
    return {
        "population_census_2011": cm(r, "population", r["population"], "persons",
            "Census 2011 total population (persons enumerated), %s" % who, scope),
        "urban_share": cm(r, "urban_share_pct", r["urban_share_pct"], "percent",
            "urban population / total population (Census 2011)", scope,
            urban_population=r["urban_population"], total_population=r["population"]),
        "literacy_total": cm(r, "literacy_total_pct", r["literacy_total_pct"], "percent",
            "literates / population aged 7+ (Census 2011; persons)", scope),
        "literacy_female": cm(r, "literacy_female_pct", r["literacy_female_pct"], "percent",
            "female literates / female population aged 7+ (Census 2011)", scope),
        "literacy_male": cm(r, "literacy_male_pct", r["literacy_male_pct"], "percent",
            "male literates / male population aged 7+ (Census 2011)", scope),
        "sex_ratio_census_2011": cm(r, "sex_ratio_f_per_1000m", r["sex_ratio_f_per_1000m"], "females_per_1000_males",
            "females per 1000 males, all ages (Census 2011)", scope),
        "child_sex_ratio_0_6": cm(r, "child_sex_ratio_0_6", r["child_sex_ratio_0_6"], "females_per_1000_males",
            "females per 1000 males, population aged 0-6 (Census 2011)", scope),
        "sc_share": cm(r, "sc_share_pct", r["sc_share_pct"], "percent",
            "Scheduled Caste population / total population (Census 2011)", scope),
        "st_share": cm(r, "st_share_pct", r["st_share_pct"], "percent",
            "Scheduled Tribe population / total population (Census 2011)", scope),
        "work_participation_rate_census_2011": cm(r, "work_participation_pct", r["work_participation_pct"], "percent",
            "total workers (main + marginal) / total population, all ages (Census 2011); NOT age-restricted - not comparable to PLFS WPR",
            scope, workers_total=r["workers_total"], total_population=r["population"]),
    }


# ---------- 1. Census districts + state ----------
disc = []
for d in canon:
    x = doc["districts"][d]
    old = {k: x.get(k) for k in ("literacy_total", "literacy_female", "urban_share", "population_census_2011")}
    new = census_block(census[d], "district")
    # cross-check vs DES raw record (independent of earlier patches => idempotent)
    dr = des_raw.get(d, {})
    xc = {}
    for k, desk in (("literacy_total", "literacy_total_pct"), ("literacy_female", "literacy_female_pct"),
                    ("literacy_male", "literacy_male_pct")):
        dv = dr.get(desk)
        if dv is not None and dv == dv and abs(dv - new[k]["value"]) > 0.2:
            note = ("DES DataLab (statedata.bihar.gov.in) shows %.2f vs Census 2011 PCA %.2f (diff %+.2f pp); Census ORGI value retained"
                    % (dv, new[k]["value"], dv - new[k]["value"]))
            new[k]["cross_check"] = note
            xc[k] = {"des": dv, "census": new[k]["value"]}
    dp = dr.get("census2011_population")
    if dp is not None and dp == dp and int(dp) != new["population_census_2011"]["value"]:
        new["population_census_2011"]["cross_check"] = "DES DataLab shows %d vs Census 2011 PCA %d; Census ORGI value retained" % (dp, new["population_census_2011"]["value"])
        xc["population"] = {"des": dp, "census": new["population_census_2011"]["value"]}
    if xc:
        disc.append({"district": d, **xc})
    x.update(new)
    x.pop("population_density_note", None)

doc["state"].update(census_block(census["Bihar (state)"], "state"))
doc["state"]["households_census_2011"] = cm(census["Bihar (state)"], "households", census["Bihar (state)"]["households"],
    "households", "number of households enumerated (Census 2011)", "state")
changes.append("districts: replaced 10 Census-2011 fields (population, urban_share, literacy total/female/male, sex_ratio, child_sex_ratio_0_6, sc_share, st_share, work_participation_rate) x 38 = 380 metrics, sourced from ORGI PCA; DES literacy/urban/population superseded")
changes.append("state: added 10 Census-2011 state metrics + households_census_2011 (STATE_OR_REGION_ONLY)")
changes.append("cross_check notes added where DES differs from Census by >0.2 pp (or population differs): %d districts" % len(disc))

# ---------- 2. UDISE+ 2024-25 (state) ----------
g = json.load(open(RAW / "gapfill_2026.json"))["udise_2024_25"]
LV = {"primary_1_5": "Classes 1-5", "upper_primary_6_8": "Classes 6-8", "elementary_1_8": "Classes 1-8",
      "secondary_9_10": "Classes 9-10", "higher_secondary_11_12": "Classes 11-12",
      "secondary_1_10": "Classes 1-10 (cohort)", "higher_secondary_1_12": "Classes 1-12 (cohort)"}
DEN = {"ger": "GER = total enrolment in %s / population of official age group for the level (UDISE+ 2024-25; %s)",
       "dropout": "Dropout rate, %s = share of cohort enrolled in the level that left school before completing it (UDISE+ cohort-flow method, 2024-25; %s)",
       "transition": "Transition rate %s = students enrolled in first class of next level in 2024-25 / students enrolled in last class of preceding level in 2023-24 (UDISE+; %s)",
       "retention": "Retention rate, %s = share of students enrolled at start of cohort (Class 1) still enrolled in the last class of the level (UDISE+ 2024-25; %s)"}
GEN = {"total": "all students", "boys": "boys", "girls": "girls"}
ud = {}
for fam in ("ger", "dropout", "transition", "retention"):
    for lvl, rec in g[fam].items():
        label = LV.get(lvl, lvl.replace("_", " to ", 1) if fam == "transition" else lvl)
        for gk in ("total", "boys", "girls"):
            key = "udise_%s_%s_%s" % (fam, lvl, gk)
            ud[key] = {"value": rec[gk], "unit": "percent", "year": "2024-25",
                       "denominator": DEN[fam] % (label, GEN[gk]),
                       "source_org": g["source_org"], "document": g["document"], "url": g["url"],
                       "page": g["page_pdf"][fam], "page_basis": "PDF page of booklet",
                       "status": "STATE_OR_REGION_ONLY", "granularity": "state (Bihar)",
                       "india_value": rec["india_total"] if gk == "total" else None,
                       "india_comparator_note": ("India, all students, same indicator" if gk == "total"
                                                 else "India gender-specific value not extracted; compare with total only")}
for lvl, rec in g["ptr"].items():
    ud["udise_ptr_" + lvl] = {"value": rec["bihar"], "unit": "pupils_per_teacher", "year": "2024-25",
                              "denominator": "pupils enrolled at %s level / teachers at that level (UDISE+ 2024-25 booklet, rounded to integer in source)" % lvl.replace("_", " "),
                              "source_org": g["source_org"], "document": g["document"], "url": g["url"],
                              "page": g["page_pdf"]["ptr"], "page_basis": "PDF page of booklet",
                              "status": "STATE_OR_REGION_ONLY", "granularity": "state (Bihar)",
                              "india_value": rec["india"], "india_comparator_note": "India, same level"}
doc["state"].update(ud)
changes.append("state: added %d UDISE+ 2024-25 metrics (GER, dropout, transition, retention x total/boys/girls; PTR x4 levels) each with india_value (gender rows carry null india_value); district PTR (DES) untouched" % len(ud))

# ---------- 3. unemployment denominators + gaps ----------
URD = {
    "UR_15_59_usual_status": "unemployed / labour force, persons (male+female), rural+urban, aged 15-59, usual status (ps+ss)",
    "UR_15plus_usual_status": "unemployed / labour force, persons (male+female), rural+urban, aged 15+, usual status (ps+ss)",
    "UR_youth_15_29": "unemployed / labour force, persons (male+female), rural+urban, aged 15-29, usual status (ps+ss)",
    "UR_youth_15_29_urban_female": "unemployed / labour force, urban females only, aged 15-29, usual status (ps+ss)",
    "UR_youth_15_29_urban": "unemployed / labour force, urban persons (male+female), aged 15-29, usual status (ps+ss)",
    "UR_all_ages_cws": "unemployed / labour force, persons (male+female), rural+urban, all ages, current weekly status (CWS)",
}
for k, v in URD.items():
    if k in doc["state"] and doc["state"][k].get("value") is not None:
        doc["state"][k]["denominator"] = v
import re
for k, m in doc["state"].items():
    if k.startswith("UR_"):
        assert re.search(r"aged|all ages", m["denominator"]) and re.search(r"ps\+ss|CWS", m["denominator"]), k
changes.append("state: unemployment denominators made explicit (age band + sex/sector + status basis ps+ss or CWS); values unchanged")

dgap = {
    "education_18_25_attainment": dict(metric="Class 10/12/ITI/Graduate completion, ages 18-25",
        reason="No official district table for the 18-25 cohort obtained. Bihar Caste-Based Survey 2023 education report not obtained; PLFS 2025 gives only state-level 15+ attainment (attainment_15plus_* in state block); Census 2011 C-08 not fetched",
        recommended_source="Bihar Caste-Based Survey 2023 (GAD, Govt of Bihar) education tables; Census 2011 C-08 (educational level by age) via censusindia.gov.in"),
    "unemployment_rate": dict(metric="working-age (15-59 / 18-60) unemployment rate",
        reason="PLFS is representative only at State/UT level; no official district UR exists; not apportioned from state value",
        recommended_source="PLFS (state only) - see state block; district-level would need Census 2011 B-series or a state labour survey"),
}
for d in canon:
    for k, kw in dgap.items():
        doc["districts"][d][k] = {"value": None, "status": "GAP", "intended_granularity": "district", **kw}
changes.append("districts: education_18_25_attainment and unemployment_rate kept as explicit GAP with updated reasons (x38)")

new_gaps = [
    dict(metric="Working-age (15-59 / 18-60) unemployment rate", intended_granularity="district",
         reason="PLFS published only at State/UT level; state UR carried in state block, never apportioned to districts",
         recommended_source="PLFS (mospi.gov.in) state-only; Census 2011 B-series/B-01 for work status by district"),
    dict(metric="Education attainment of cohort aged 18-25 (Class 10/12/ITI/graduate completion)", intended_granularity="district",
         reason="Bihar Caste-Based Survey 2023 education report not obtained; Census 2011 C-08 not fetched",
         recommended_source="Bihar Caste-Based Survey 2023 (GAD) tables; Census 2011 C-08"),
    dict(metric="Education attainment of cohort aged 18-25", intended_granularity="state",
         reason="PLFS 2025 tables obtained give 15+ attainment (not 18-25); age-cohort cross-tab not extracted",
         recommended_source="PLFS 2025 unit-level data / Appendix tables by age group; Bihar Caste-Based Survey 2023"),
    dict(metric="UDISE+ dropout / transition / retention", intended_granularity="district",
         reason="State-level 2024-25 values obtained (state block, udise_*); district report cards not fetched",
         recommended_source="udiseplus.gov.in district report cards 2024-25"),
    dict(metric="AISHE GER 18-23 & college density", intended_granularity="district",
         reason="AISHE report not obtained; AISHE publishes GER at state level only (college density per lakh population is district-level in AISHE tables)",
         recommended_source="aishe.gov.in AISHE 2022-23 final report (state GER; district college density tables)"),
    dict(metric="AISHE GER 18-23", intended_granularity="state",
         reason="AISHE report not fetched; RBI table 1 GER parse is state-level and column labels need manual mapping",
         recommended_source="aishe.gov.in AISHE 2022-23 final report"),
    dict(metric="Net out-migration rate & destination corridors", intended_granularity="district",
         reason="No official district migration table obtained (Census 2011 D-series not fetched); not inferred from state values",
         recommended_source="Census 2011 D-03/D-05 tables; PLFS migration module (state only)"),
]
for ng in new_gaps:
    ng.update(value=None, status="GAP")
keys = {(ng["metric"], ng["intended_granularity"]) for ng in new_gaps}
drop = {"UDISE+ dropout (secondary/higher secondary)", "AISHE GER 18-23 & college density",
        "Net out-migration rate & destination corridors"}
kept = [g0 for g0 in doc["gaps"] if (g0.get("metric"), g0.get("intended_granularity")) not in keys
        and g0.get("metric") not in drop]
ordered = []
for g0 in new_gaps + kept:
    ordered.append({"value": None, "status": "GAP", "metric": g0["metric"],
                    "intended_granularity": g0["intended_granularity"], "reason": g0["reason"],
                    "recommended_source": g0["recommended_source"]})
doc["gaps"] = ordered
changes.append("gaps: %d entries (district UR, 18-25 attainment district+state, UDISE district, AISHE district+state, district out-migration, plus retained remittance / MGNREGA-e-Shram / census towns)" % len(ordered))

# ---------- 4. _meta ----------
m = doc["_meta"]
m["patched_by"] = SCRIPT
m["patch_changes"] = changes
m["patch_discrepancies_des_vs_census"] = disc
m["patch_note"] = "Census 2011 values from ORGI PCA supersede DES DataLab. UDISE+ 2024-25 values are state-level only; PTR district values from DES unchanged. All proposals are proposals, none included here."
json.dump(doc, open(OUT, "w"), indent=1, ensure_ascii=False)
print("changes:", *changes, sep="\n- ")
print("discrepancies:", len(disc))
