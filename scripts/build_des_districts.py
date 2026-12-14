#!/usr/bin/env python3
"""Merge DES DataLab district records (by-code run is authoritative; click run fills codes not covered),
parse numbers, and run consistency checks:
  1. districtName inside each record must match the district key.
  2. implied population = GDDP / per-capita (2023-24) must be 1.10-1.50x the record's Census-2011 population
     (Bihar decadal growth 2001-11 was 25.4%; 12+ years later this ratio should be ~1.25-1.40).
  3. Census-2011 populations flagged where the pair East/West Champaran is swapped relative to implied population.
Output: data/raw_extracted/des_districts_clean.json / .csv
"""
import json, re, pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
ALIAS = json.loads((ROOT / "data/district_names.json").read_text())["aliases"]
ALIAS.update({"Kaimur(Bhabua)": "Kaimur", "West_Champaran": "West Champaran", "East_Champaran": "East Champaran"})
CANON = json.loads((ROOT / "data/district_names.json").read_text())["districts"]
bycode = json.loads((ROOT / "data/raw_extracted/des_district_by_code.json").read_text())
click = json.loads((ROOT / "data/raw_extracted/des_district_details.json").read_text())["districts"]


def num(s):
    if s is None: return None
    m = re.search(r"-?[\d,]+\.?\d*", str(s))
    return float(m.group().replace(",", "")) if m else None


recs = {}
for code, j in bycode.items():
    recs[ALIAS.get(j["districtName"], j["districtName"])] = (j, f"getDistrictDetails?districtCode={code}")
for k, v in click.items():
    j = v["data"]
    if k not in recs and "districtName" in j and ALIAS.get(j["districtName"], j["districtName"]) == k:
        recs[k] = (j, v["request_url"].split("/")[-1])

rows = []
for d in CANON:
    if d not in recs:
        rows.append({"district": d, "status": "GAP", "issue": "no DES record"}); continue
    j, req = recs[d]
    r = {"district": d, "des_request": req, "year": j.get("year"),
         "gddp_current_inr_lakh": num(j.get("gddpValue")), "per_capita_gddp_current_inr": num(j.get("pci")),
         "census2011_population": num(j.get("populationCensus")), "census2011_rural_pop": num(j.get("ruralPopulation")),
         "census2011_urban_pop": num(j.get("urbanPopulationTotal")), "pop_density_per_sqkm": num(j.get("populationDensityTotal")),
         "geo_area_sqkm": num(j.get("geoArea")), "literacy_total_pct": num(j.get("literarcyRateTotal")),
         "literacy_male_pct": num(j.get("maleLiteracyRate")), "literacy_female_pct": num(j.get("femaleLiteracyRate")),
         "foodgrain_mt": num(j.get("foodGrainProduction")), "rice_mt": num(j.get("riceProduction")),
         "wheat_mt": num(j.get("wheatProduction")), "maize_mt": num(j.get("maizeProduction")),
         "forest_area_ha": num(j.get("forestArea")), "villages": num(j.get("village")), "schools": num(j.get("noOfSchools")),
         "teachers": num(j.get("noOfTeachers")), "ptr": num(j.get("ptr")), "blocks": j.get("noOfBlocks"),
         "gram_panchayats": j.get("gramPanchayat"), "ulbs": j.get("ulb"), "status": "VERIFIED", "issue": None}
    if r["gddp_current_inr_lakh"] and r["per_capita_gddp_current_inr"] and r["census2011_population"]:
        implied = r["gddp_current_inr_lakh"] * 1e5 / r["per_capita_gddp_current_inr"]
        r["implied_pop_2023_24"] = round(implied)
        r["implied_to_census_ratio"] = round(implied / r["census2011_population"], 3)
    rows.append(r)

df = pd.DataFrame(rows).set_index("district")
# Champaran check: is the census pop swapped between East and West?
e, w = df.loc["East Champaran"], df.loc["West Champaran"]
if abs(e.implied_pop_2023_24 / w.census2011_population - 1.3) < abs(e.implied_to_census_ratio - 1.3):
    for d, other in (("East Champaran", "West Champaran"), ("West Champaran", "East Champaran")):
        df.loc[d, "issue"] = ("DES record carries the other Champaran's Census-2011 population/area/literacy fields "
                              "(implied 2023-24 pop matches the swapped value). GDDP & per-capita kept; Census fields set null.")
    for col in ["census2011_population", "census2011_rural_pop", "census2011_urban_pop", "pop_density_per_sqkm",
                "geo_area_sqkm", "literacy_total_pct", "literacy_male_pct", "literacy_female_pct", "implied_to_census_ratio"]:
        df.loc[["East Champaran", "West Champaran"], col] = None
bad = df[(df.implied_to_census_ratio < 1.10) | (df.implied_to_census_ratio > 1.50)]
for d in bad.index:
    df.loc[d, "issue"] = f"implied/census ratio {df.loc[d,'implied_to_census_ratio']} outside 1.10-1.50: check"
    df.loc[d, "status"] = "FLAGGED"
df.reset_index().to_csv(ROOT / "data/raw_extracted/des_districts_clean.csv", index=False)
(ROOT / "data/raw_extracted/des_districts_clean.json").write_text(df.reset_index().to_json(orient="records", indent=1))
print(df[["per_capita_gddp_current_inr", "census2011_population", "implied_to_census_ratio", "status"]].sort_values("per_capita_gddp_current_inr").to_string())
print(df[df.issue.notna()][["issue"]].to_string())
