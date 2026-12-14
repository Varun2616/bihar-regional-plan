#!/usr/bin/env python3
"""Wave-1 patch for data/health_disasters.json (idempotent).

Run: scripts/safe.sh .venv/bin/python -I scripts/wave1_patch_health.py

Adds NCRB ADSI 2024 / PIB-NCRB forces-of-nature state metrics, narrows the
disaster-death GAP, adds a data-resolution index, tightens denominators.
Never changes a numeric value; never apportions state numbers to districts.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "health_disasters.json"
GAPFILL = ROOT / "data" / "raw_extracted" / "gapfill_2026.json"

d = json.loads(OUT.read_text())
g = json.loads(GAPFILL.read_text())
n = g["ncrb_adsi_2024"]
p = g["pib_heat_deaths_2018_2022"]
S = d["state"]
changes = []

NCRB_DOC = "Accidental Deaths & Suicides in India (ADSI) 2024"
NCRB_URL = n["url"]
NCRB_ORG = "National Crime Records Bureau, Ministry of Home Affairs"
NCRB_PAGES = "Table 1.9 (pp. 57-62 of PDF)"
DEN_DEATHS = ("accidental deaths attributable to the named force of nature, as reported by "
              "Bihar Police to NCRB, calendar year 2024")


def ncrb_cause(key, label, extra_note=None):
    c = n["forces_of_nature_by_cause"][key]
    m = {
        "value": int(c["total"]),
        "unit": "deaths",
        "year": "2024",
        "denominator": DEN_DEATHS,
        "source_org": NCRB_ORG,
        "document": NCRB_DOC,
        "url": NCRB_URL,
        "page": NCRB_PAGES,
        "status": "STATE_OR_REGION_ONLY",
        "granularity": "state (Bihar)",
        "male": int(c["male"]),
        "female": int(c["female"]),
        "transgender": int(c["transgender"]),
        "cause": label,
    }
    if extra_note:
        m["note"] = extra_note
    return m


# ---------------------------------------------------------------- 1. new state metrics
S["deaths_lightning_2024"] = ncrb_cause(
    "lightning", "Lightning",
    "NCRB text (ADSI 2024 summary, Forces of Nature): 'Under Lightning, Madhya Pradesh (577), "
    "Bihar (360), ...' - Bihar is the 2nd-largest victim State.")
S["deaths_heat_sunstroke_2024"] = ncrb_cause("heat_sun_stroke", "Heat / sun stroke")
S["deaths_cold_exposure_2024"] = ncrb_cause("exposure_to_cold", "Exposure to cold")
S["deaths_flood_ncrb_2024"] = ncrb_cause(
    "flood", "Flood",
    "DEFINITION DIFFERS from state.flood_season_2025: this is the NCRB police-reported accidental-death "
    "count for calendar year 2024 (cause = flood); flood_season_2025 is the Disaster Management Department "
    "(DMD) cumulative monsoon-season report for 2025 (till 11-10-2025). Different year, agency and "
    "reporting basis; the two are kept side by side and NOT reconciled or combined.")

fon_total = int(n["forces_of_nature_total"])
S["deaths_forces_of_nature_total_2024"] = {
    "value": fon_total,
    "unit": "deaths",
    "year": "2024",
    "denominator": "all accidental deaths attributable to forces of nature (all causes in Table 1.9) "
                   "reported by Bihar Police to NCRB, calendar year 2024",
    "source_org": NCRB_ORG,
    "document": NCRB_DOC,
    "url": NCRB_URL,
    "page": NCRB_PAGES,
    "status": "STATE_OR_REGION_ONLY",
    "granularity": "state (Bihar)",
    "male": int(sum(c["male"] for c in n["forces_of_nature_by_cause"].values())),
    "female": int(sum(c["female"] for c in n["forces_of_nature_by_cause"].values())),
    "transgender": int(sum(c["transgender"] for c in n["forces_of_nature_by_cause"].values())),
    "india_total": int(n["india_forces_of_nature_total"]),
    "share_of_india_pct": n["share_of_india_pct"],
    "share_of_india_note": "published share (13.0%); India total 7,903 deaths from forces of nature in 2024",
    "by_cause": {k: int(v["total"]) for k, v in n["forces_of_nature_by_cause"].items()},
}

t12 = n["table_1_2"]
S["accidental_death_rate_2024"] = {
    "value": t12["rate_per_lakh"],
    "unit": "per_100000_projected_population",
    "year": "2024",
    "denominator": "total accidental deaths (all causes) per 1,00,000 projected mid-year population",
    "source_org": NCRB_ORG,
    "document": NCRB_DOC,
    "url": NCRB_URL,
    "page": "Table 1.2 (p. 35 of PDF)",
    "status": "STATE_OR_REGION_ONLY",
    "granularity": "state (Bihar)",
    "total_accidental_deaths": int(t12["total_accidental"]),
    "forces_of_nature_deaths": int(t12["forces_of_nature"]),
    "other_causes_deaths": int(t12["other_causes"]),
    "share_of_india_total_accidental_pct": t12["pct_share_india"],
    "projected_population_lakh": t12["projected_pop_lakh"],
}

series = {k: int(v) for k, v in p["series"].items()}
S["heat_deaths_series_2018_2022"] = {
    "value": series,
    "unit": "deaths",
    "year": "2018-2022",
    "denominator": "deaths due to heat / sun stroke reported to NCRB, by calendar year",
    "source_org": "Ministry of Earth Sciences (data: NCRB), via Parliament answer published by PIB",
    "document": p["document"],
    "url": p["url"],
    "page": "Annexure-1",
    "status": "STATE_OR_REGION_ONLY",
    "granularity": "state (Bihar)",
    "five_year_mean_2018_2022": round(sum(series.values()) / len(series), 1),
    "five_year_mean_label": "COMPUTED arithmetic mean of the five published annual values "
                            "(not a published figure); published values are in 'value'",
    "continuity_note": "2024 figure (NCRB ADSI) is deaths_heat_sunstroke_2024; 2023 not obtained",
}
assert S["heat_deaths_series_2018_2022"]["five_year_mean_2018_2022"] == p["five_year_avg"] == 93.4
changes.append("added state metrics: deaths_lightning_2024, deaths_heat_sunstroke_2024, "
               "deaths_cold_exposure_2024, deaths_flood_ncrb_2024, deaths_forces_of_nature_total_2024, "
               "accidental_death_rate_2024, heat_deaths_series_2018_2022 (NCRB ADSI 2024; PIB/MoES)")

# ---------------------------------------------------------------- integrity check on causes
assert sum(S["deaths_forces_of_nature_total_2024"]["by_cause"].values()) == fon_total == 1028
bc = S["deaths_forces_of_nature_total_2024"]["by_cause"]
assert (S["deaths_lightning_2024"]["value"] + S["deaths_heat_sunstroke_2024"]["value"]
        + S["deaths_cold_exposure_2024"]["value"] + S["deaths_flood_ncrb_2024"]["value"]
        + bc["other_natural_causes"]) == fon_total

# ---------------------------------------------------------------- 2. gaps
OLD_PREFIX = "Lightning/heat/cold-wave deaths"
NEW_GAP_METRIC = "district-level lightning/heat/cold deaths"
gaps = [x for x in d["gaps"] if not x.get("metric", "").startswith(OLD_PREFIX)
        and x.get("metric") != NEW_GAP_METRIC]
gaps.insert(0, {
    "value": None,
    "status": "GAP",
    "metric": NEW_GAP_METRIC,
    "intended_granularity": "district",
    "reason": "NCRB ADSI publishes forces-of-nature deaths by State/UT and for 53 mega-cities only, not "
              "by district; state totals now loaded (deaths_*_2024). State values must not be apportioned "
              "to districts.",
    "recommended_source": "Bihar Disaster Management Dept ex-gratia (4 lakh) registers / BSDMA lightning & "
                          "heat-wave death records by district",
})
d["gaps"] = gaps
changes.append("replaced state+district lightning/heat/cold GAP with narrower district-only GAP")

# district-level GAP stub: keep keys, make reason accurate (no value change)
for dn, dd in d["districts"].items():
    x = dd.get("disaster_deaths_5yr_avg")
    if isinstance(x, dict) and x.get("status") == "GAP":
        x["reason"] = ("only 2025 flood-season DMD reports obtained (flood deaths only); NCRB gives "
                       "lightning/heat/cold deaths at state level only (see state.deaths_*_2024)")
        x["recommended_source"] = ("Bihar DMD ex-gratia registers; BSDMA; district-level records "
                                   "(NCRB ADSI has no district table)")
changes.append("district disaster_deaths_5yr_avg GAP: reason/source text updated (still GAP, no value)")

# ---------------------------------------------------------------- 3. resolution index
district_resolved = ["flood_affected_2025_season"]
S["annual_disaster_burden_index_inputs"] = {
    "value": {
        "district_resolved": [
            {"metric": "flood_affected_2025_season",
             "location": "districts.<name>.flood_affected_2025_season",
             "type": "boolean (district listed among 23 DMD flood-affected districts)",
             "source_org": "Disaster Management Department, Govt of Bihar",
             "status": "VERIFIED"}],
        "state_only": ["deaths_lightning_2024", "deaths_heat_sunstroke_2024", "deaths_cold_exposure_2024",
                       "deaths_flood_ncrb_2024", "deaths_forces_of_nature_total_2024",
                       "heat_deaths_series_2018_2022", "heat_wave_days", "cold_wave_days",
                       "flood_season_2025"],
        "district_gaps": ["disaster_deaths_5yr_avg (lightning/heat/cold)", "crop & housing damage",
                          "AES/JE, Kala-azar, dengue, ADD deaths", "JJM tap-water coverage"],
        "guidance": "Only flood exposure is district-resolved (binary flag). A district-level composite "
                    "disaster-burden index cannot be built from verified data; use flood flag at district "
                    "level and state values as context only.",
    },
    "unit": "metadata",
    "year": "2024-2025",
    "denominator": "inventory of available disaster indicators by spatial resolution",
    "source_org": "derived (this file)",
    "document": "derived inventory, no new numbers",
    "url": None,
    "status": "STATE_OR_REGION_ONLY",
    "granularity": "state (Bihar)",
    "derived": True,
}
changes.append("added state.annual_disaster_burden_index_inputs (derived inventory; only flood is district-resolved)")

# ---------------------------------------------------------------- 4. denominator audit
SD = " [below -2 standard deviations of the WHO child growth standard]"


def set_den(m, text, tag):
    if isinstance(m, dict) and m.get("denominator") != text:
        m["denominator"] = text
        return True
    return False


def audit(key, den, extra=None):
    m = S.get(key)
    if not m:
        return
    hit = set_den(m, den, key)
    for k, v in (extra or {}).items():
        if m.get(k) != v:
            m[k] = v
            hit = True
    if hit:
        changes.append(f"audit state.{key}: denominator/notes clarified")


audit("imr_srs", "infant deaths (age under 1 year) per 1,000 live births, SRS annual estimate",
      {"primary_source": "Sample Registration System (SRS), Office of the Registrar General of India; compiled by RBI"})
audit("mmr_srs", "maternal deaths per 1,00,000 live births, SRS, 3-year pooled period "
                 "(RBI Table 5 note: 'proportion of maternal deaths per 1,00,000 live births reported under the SRS')",
      {"primary_source": "Sample Registration System (SRS), Office of the Registrar General of India; compiled by RBI"})
audit("death_rate_srs", "crude deaths per 1,000 mid-year population, SRS",
      {"primary_source": "Sample Registration System (SRS), Office of the Registrar General of India; compiled by RBI"})
audit("mpi_headcount_state", "population multidimensionally poor / total population (NITI Aayog National MPI, "
                             "NFHS-5 2019-21 round; 2015-16 = NFHS-4)",
      {"primary_source": "NITI Aayog National MPI; compiled by RBI"})
audit("tfr_nfhs6", "total fertility rate: children per woman aged 15-49 (NFHS-6 fact sheet indicator 18)")
audit("institutional_births_nfhs6", "births in a health facility as % of births in the 5 years before the "
                                    "survey (NFHS-6 indicator 35)")
audit("stunting_u5_nfhs6", "children under 5 years with height-for-age" + SD + " (%)")
audit("wasting_u5_nfhs6", "children under 5 years with weight-for-height" + SD + " (%)")
audit("underweight_u5_nfhs6", "children under 5 years with weight-for-age" + SD + " (%)")
audit("full_immunisation_nfhs6",
      "children age 12-23 months fully vaccinated (BCG, measles-containing vaccine, 3 doses each of polio "
      "excl. birth dose and DPT/penta) based on vaccination card or mother's recall (%)")
audit("women_10plus_schooling_nfhs6", "women age 15-49 with 10 or more years of schooling (%)")
audit("diarrhoea_u5_nfhs6", "children under 5 years with diarrhoea in the 2 weeks preceding the survey (%)")
audit("health_insurance_nfhs6", "households with any usual member covered under a health insurance/financing "
                                "scheme (%)")
audit("public_health_expenditure",
      "expenditure on health by the Bihar State Government (RBI Table 18; INR crore)",
      {"price_basis": "not stated in RBI table; used as published, do not deflate or mix with constant-price series",
       "primary_source": "National Health Profile, CBHI/DGHS, MoHFW; compiled by RBI"})
audit("heat_wave_days", "average number of heat-wave days in the calendar year (RBI Table 104; "
                        "source line: ENVISTATS India, MoSPI)")
audit("cold_wave_days", "average number of cold-wave days in the calendar year (RBI Table 103; "
                        "source line: ENVISTATS India, MoSPI)")
audit("flood_season_2025", "cumulative monsoon-season totals as published by DMD (till 11-10-2025); "
                           "'lives_lost' is quoted verbatim ('Khagaria-2') and is not a statewide total of "
                           "verified deaths; not comparable with NCRB flood deaths (deaths_flood_ncrb_2024)")
audit("govt_hospitals_beds_2022",
      "government hospitals and beds (Central, State and local-body) as on 31.12.2022; "
      "columns: hospitals Rural/Urban/Total, beds Rural/Urban/Total",
      {"primary_source": "National Health Profile, CBHI, MoHFW; compiled by RBI",
       "note": "column order confirmed against RBI Table 17 header (text lines 3556-3567): "
               "hospitals R/U/T then beds R/U/T; Bihar row 1,761 / 101 / 1,862 / 12,125 / 14,393 / 26,518"})

# district NFHS-5 sheets: append the confirmed WHO -2 SD definition (nfhs5_bihar_state.txt fn 18) and 5-year frame
for dn, dd in d["districts"].items():
    for key, base in (("stunting_u5", "height-for-age"), ("wasting_u5", "weight-for-height"),
                      ("underweight_u5", "weight-for-age")):
        m = dd.get(key)
        if isinstance(m, dict) and m.get("denominator") and "-2 standard" not in m["denominator"]:
            m["denominator"] = m["denominator"] + SD
    m = dd.get("institutional_births")
    if isinstance(m, dict) and m.get("denominator") and "5 years before" not in m["denominator"]:
        m["denominator"] = "Institutional births (%), births in the 5 years before the survey"
    m = dd.get("diarrhoea_prevalence_u5_2wk")
    if isinstance(m, dict) and m.get("denominator") and "children under 5" not in m["denominator"].lower():
        m["denominator"] = "Children under 5 years with diarrhoea in the 2 weeks preceding the survey (%)"
changes.append("audit districts.*: stunting/wasting/underweight denominators now state WHO below -2 SD "
               "(NFHS-5 footnote 18); institutional births 5-year frame; diarrhoea age group (values unchanged)")

# ---------------------------------------------------------------- 5. meta
meta = d["_meta"]
meta["patched_by"] = "scripts/wave1_patch_health.py (health-disaster-auditor, Wave-1 gap-fill)"
meta["patch_date"] = "2026-12-14"
# idempotent: keep entries from earlier runs, append any new ones (re-runs change nothing)
prev = list(meta.get("patch_changes", []))
meta["patch_changes"] = prev + [c for c in changes if c not in prev]
meta["patch_note"] = ("No numeric value in pre-existing metrics was altered; no state value apportioned to "
                      "districts; NCRB police-reported flood deaths (2024) and DMD flood-season figures (2025) "
                      "are kept separate.")

OUT.write_text(json.dumps(d, indent=1, ensure_ascii=False))
print("ok", len(d["districts"]), "districts;", len(meta["patch_changes"]), "change entries")
