#!/usr/bin/env python3
"""Census 2011 Primary Census Abstract (district level, ORGI) -> Bihar 38 districts.
Source: https://censusindia.gov.in/nada/index.php/catalog/42557/download/46183/2011-IndiaStateDist-0000.xlsx
Outputs data/raw_extracted/census2011_pca_bihar.{json,csv}; patches the nulled Champaran Census fields
in des_districts_clean.json (recording patched_from)."""
import json, pathlib, openpyxl, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = "https://censusindia.gov.in/nada/index.php/catalog/42557/download/46183/2011-IndiaStateDist-0000.xlsx"
names = json.loads((ROOT / "data/district_names.json").read_text())
canon = set(names["districts"]); alias = names["aliases"]
fix = lambda n: n if n in canon else alias.get(n, n)

wb = openpyxl.load_workbook(ROOT / "sources/census2011_pca_district.xlsx", read_only=True)
rows = wb["Data"].iter_rows(values_only=True); hdr = next(rows)
recs = {}
for r in rows:
    r = dict(zip(hdr, r))
    if r["State"] == "10" and r["Level"] in ("STATE", "DISTRICT"):
        key = "Bihar (state)" if r["Level"] == "STATE" else fix(r["Name"].strip())
        recs.setdefault(key, {"district": key, "census_code": r["District"]})[r["TRU"].lower()] = r
out = []
for k, v in recs.items():
    t, u = v["total"], v.get("urban") or {}
    p7 = t["TOT_P"] - t["P_06"]; f7 = t["TOT_F"] - t["F_06"]; m7 = t["TOT_M"] - t["M_06"]
    out.append({"district": k, "census_code": v["census_code"], "households": t["No_HH"], "population": t["TOT_P"],
                "male": t["TOT_M"], "female": t["TOT_F"], "urban_population": u.get("TOT_P"), "rural_population": v["rural"]["TOT_P"],
                "urban_share_pct": round(100 * u.get("TOT_P", 0) / t["TOT_P"], 2), "sex_ratio_f_per_1000m": round(1000 * t["TOT_F"] / t["TOT_M"]),
                "child_sex_ratio_0_6": round(1000 * t["F_06"] / t["M_06"]),
                "literacy_total_pct": round(100 * t["P_LIT"] / p7, 2), "literacy_male_pct": round(100 * t["M_LIT"] / m7, 2),
                "literacy_female_pct": round(100 * t["F_LIT"] / f7, 2), "sc_share_pct": round(100 * t["P_SC"] / t["TOT_P"], 2),
                "st_share_pct": round(100 * t["P_ST"] / t["TOT_P"], 2), "workers_total": t["TOT_WORK_P"],
                "work_participation_pct": round(100 * t["TOT_WORK_P"] / t["TOT_P"], 2),
                "source_org": "Office of the Registrar General & Census Commissioner, India", "document": "Census 2011 Primary Census Abstract (district)", "url": URL})
dist = [o for o in out if o["district"] in canon]
assert len(dist) == 38 and {o["district"] for o in dist} == canon, sorted(set(o["district"] for o in out) ^ canon)
(ROOT / "data/raw_extracted/census2011_pca_bihar.json").write_text(json.dumps(out, indent=1))
pd.DataFrame(out).to_csv(ROOT / "data/raw_extracted/census2011_pca_bihar.csv", index=False)

# patch DES Champaran nulls from the primary Census source
p = ROOT / "data/raw_extracted/des_districts_clean.json"; des = json.loads(p.read_text()); C = {o["district"]: o for o in dist}
for r in des:
    if r["district"] in ("East Champaran", "West Champaran") and r.get("census2011_population") is None:
        c = C[r["district"]]
        r.update(census2011_population=c["population"], census2011_rural_pop=c["rural_population"], census2011_urban_pop=c["urban_population"],
                 literacy_total_pct=round(c["literacy_total_pct"], 1), literacy_male_pct=round(c["literacy_male_pct"], 1),
                 literacy_female_pct=round(c["literacy_female_pct"], 1),
                 implied_to_census_ratio=round(r["implied_pop_2023_24"] / c["population"], 3) if r.get("implied_pop_2023_24") else None,
                 patched_from={"fields": ["census2011_population", "census2011_rural_pop", "census2011_urban_pop", "literacy_*"], "url": URL},
                 status="VERIFIED", issue="Census fields patched from ORGI Census 2011 PCA (DES record had them swapped); area/density remain null")
p.write_text(json.dumps(des, indent=1, ensure_ascii=False))
st = [o for o in out if o["district"] == "Bihar (state)"][0]
print("state", st["population"], st["literacy_total_pct"], st["urban_share_pct"])
for d in ("East Champaran", "West Champaran", "Patna", "Sheohar"): print(d, C[d]["population"], C[d]["literacy_total_pct"], C[d]["urban_share_pct"])
print([ (r["district"], r["implied_to_census_ratio"]) for r in des if "Champaran" in r["district"]])
