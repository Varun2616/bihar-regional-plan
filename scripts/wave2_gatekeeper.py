#!/usr/bin/env python3
"""WAVE 2 - citation-factcheck-auditor (blocking gate).

Reads the four Wave-1 JSONs and:
  1. validates every metric against the citation schema (value/unit/year/denominator/source_org/document/url/status)
     - page may be null for xlsx/html sources; value may be a number, list or dict (series) ; GAP must have value null;
       STATE_OR_REGION_ONLY must carry `granularity`; district nodes may never carry STATE_OR_REGION_ONLY
  2. rejects values whose URL is empty or whose host is not on the official-source whitelist (strict domain-suffix match)
  3. denominators: unemployment must name an age band AND a status basis (ps+ss / CWS); education cohorts must be stated;
     MPI must say headcount / intensity; nothing labelled 18-25 may carry a value (or a literacy-derived value)
  4. asserts the 38 district keys match data/bihar_38_districts.geojson exactly
  5. range sanity checks (percentages 0-100, MPI 0-1, non-negative counts)
  6. cross-source checks (Census sum, NCRB causes, AAI airports, Census vs DES literacy, UDISE retention, heat context, ...)
  7. mandatory STATE_OR_REGION_ONLY / GAP assertions (working-age UR, district lightning/heat deaths, 18-25 cohort)
Emits data/verified_master_bihar.json and reports/data_gaps_audit.md. Exits non-zero if the gate fails.
"""
import json, re, sys, pathlib, datetime
from collections import Counter, OrderedDict
from urllib.parse import urlparse

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data/raw_extracted"
FILES = ["macro_fiscal", "human_capital_labour", "health_disasters", "geo_infra"]
# domain-suffix whitelist (host == d or host endswith "." + d).  Official / primary publishers only.
WHITELIST = ("gov.in", "nic.in", "rbi.org.in", "nfhsiips.in", "prsindia.org", "mospi.gov.in",
             "censusindia.gov.in", "ncrb.mha.gov.in", "udiseplus.gov.in", "pib.gov.in",
             "aai.aero", "bsdma.org", "worldbank.org", "un.org")
# AAI publishes its Traffic News on the host aaimgmt.aai.aero.in (an aai.aero.in subdomain, NOT aai.aero).
# Whitelisted as an EXACT host only (not the whole aai.aero.in zone) and flagged in the report for human confirmation.
WHITELIST_EXACT_HOSTS = ("aaimgmt.aai.aero.in",)
SECONDARY_HOSTS = ("prsindia.org",)   # reproduces Bihar budget documents; accepted but flagged as secondary
STATUSES = ("VERIFIED", "STATE_OR_REGION_ONLY", "GAP")
REQUIRED = ["value", "unit", "year", "denominator", "source_org", "document", "url", "status"]
UR_AGE = re.compile(r"(15-29|15-59|15\+|15 years and above|all ages|aged 15)", re.I)
UR_BASIS = re.compile(r"(ps\+ss|usual status|current weekly status|\bCWS\b)", re.I)
EDU_COHORT = re.compile(r"(15\+|15plus|15-49|age|aged|cohort|years)", re.I)
# metric names that must NEVER carry a district value (published at state / region level only, or not published)
DISTRICT_FORBIDDEN = re.compile(r"(unemployment|(^|_)ur(_|$)|lightning|(^|_)heat(_|$)|sunstroke|cold_exposure|18_25|18-25|disaster_deaths)", re.I)

geo = json.loads((ROOT / "data/bihar_38_districts.geojson").read_text())
GEO_KEYS = {f["properties"]["district"] for f in geo["features"]}
issues, stripped, gaps, derived_inventories = [], [], [], []
inventory = []          # (scope, domain, key, status, path) for every metric that survives
ur_audit = []           # unemployment denominators (for the report)


def official(url):
    if not isinstance(url, str) or not url.startswith("https://"):
        return False
    h = (urlparse(url).hostname or "").lower()
    return h in WHITELIST_EXACT_HOSTS or any(h == w or h.endswith("." + w) for w in WHITELIST)


def check_metric(path, m):
    """Return cleaned metric, or None if it must be stripped."""
    name = path.split(".")[-1]
    lname = name.lower()
    domain = path.split(".")[0]
    scope = "district" if ".districts." in path else ("project" if ".projects" in path else "state")
    st = m.get("status")
    if st not in STATUSES:
        stripped.append((path, f"invalid status {st!r}")); return None
    if st == "GAP":
        if m.get("value") is not None:
            stripped.append((path, "GAP carrying a non-null value (GAP means value must be null)")); return None
        gaps.append({"path": path, **m}); inventory.append((scope, domain, name, "GAP", path)); return m
    # derived inventories (no numbers, no URL) are metadata, not metrics: moved to _meta, never counted
    if m.get("derived") and m.get("unit") == "metadata" and not m.get("url"):
        derived_inventories.append({"path": path, "document": m.get("document"), "note": "derived inventory, no new numbers; excluded from metric counts",
                                    "value": m.get("value")})
        return None
    miss = [k for k in REQUIRED if k not in m]
    if miss:
        stripped.append((path, f"missing fields {miss}")); return None
    if not official(m["url"]):
        stripped.append((path, f"empty or non-whitelisted url {m['url']!r}")); return None
    if m["value"] is None:
        stripped.append((path, f"{st} metric with null value (must be GAP)")); return None
    if st == "STATE_OR_REGION_ONLY" and not m.get("granularity"):
        stripped.append((path, "STATE_OR_REGION_ONLY without mandatory `granularity` field")); return None
    if scope == "district" and st == "STATE_OR_REGION_ONLY":
        stripped.append((path, "state/region-level value attached to a district node (never allowed)")); return None
    v, u, den = m["value"], m["unit"], (m.get("denominator") or "")
    if not den.strip():
        stripped.append((path, "empty denominator")); return None
    # forbidden district metrics (state-only / not published at district level)
    if scope == "district" and DISTRICT_FORBIDDEN.search(lname):
        stripped.append((path, f"district value for state-only/unpublished metric '{name}'")); return None
    # unemployment: age band AND status basis
    if lname.startswith("ur_") or "unemployment" in lname:
        age, basis = UR_AGE.search(den), UR_BASIS.search(den)
        ur_audit.append((path, age.group(0) if age else None, basis.group(0) if basis else None, den))
        if not (age and basis):
            stripped.append((path, f"unemployment denominator lacks age band/status basis: '{den}'")); return None
    # 18-25 cohort: never a value; never literacy-derived
    if re.search(r"18[-_]25", lname + " " + den):
        stripped.append((path, "18-25 cohort metric carrying a value (no official source obtained; must be GAP)")); return None
    # education cohort must be explicit
    if any(k in lname for k in ("attainment", "schooling", "education")) and not EDU_COHORT.search(den + " " + name):
        issues.append((path, f"education metric without explicit cohort: '{den}'"))
    # MPI: headcount ratio vs intensity must be stated
    if "mpi" in lname and not re.search(r"(headcount|intensity|score|multidimensional)", den + " " + name, re.I):
        issues.append((path, f"MPI metric does not say headcount ratio vs intensity: '{den}'"))
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if u == "percent" and not (0 <= v <= 100) and "change" not in lname:
            stripped.append((path, f"percent out of range: {v}")); return None
        if u == "index_0_1" and not (0 <= v <= 1):
            stripped.append((path, f"index out of range: {v}")); return None
        if u in ("count", "persons", "deaths", "INR", "INR_lakh", "INR_crore") and v < 0 and "deficit" not in lname and "balance" not in lname:
            stripped.append((path, f"negative {u}: {v}")); return None
    elif isinstance(v, (list, dict)):
        nums = []
        def collect(x):
            if isinstance(x, dict): [collect(i) for i in x.values()]
            elif isinstance(x, list): [collect(i) for i in x]
            elif isinstance(x, (int, float)) and not isinstance(x, bool): nums.append(x)
        collect(v)
        if u == "percent" and any(not (0 <= n <= 100) for n in nums) and "change" not in lname:
            stripped.append((path, "percent series out of range")); return None
    elif not isinstance(v, (int, float, str, bool)):
        stripped.append((path, f"unsupported value type {type(v).__name__}")); return None
    if m.get("page") is None and str(m["url"]).lower().endswith(".pdf"):
        issues.append((path, "PDF source with null page"))
    if urlparse(m["url"]).hostname in SECONDARY_HOSTS or (urlparse(m["url"]).hostname or "").endswith("prsindia.org"):
        issues.append((path, "secondary source (PRS reproduces Bihar budget documents); acceptable, but prefer budget.bihar.gov.in when reachable"))
    inventory.append((scope, domain, name, st, path))
    return m


def walk(obj, path):
    if isinstance(obj, dict) and ("value" in obj and "status" in obj):
        return check_metric(path, obj)
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            r = walk(v, f"{path}.{k}")
            if r is not None:
                out[k] = r
        return out
    if isinstance(obj, list):
        return [r for i, x in enumerate(obj) if (r := walk(x, f"{path}[{i}]")) is not None]
    return obj


def val(node, *keys):
    for k in keys:
        if not isinstance(node, dict) or k not in node:
            return None
        node = node[k]
    return node.get("value") if isinstance(node, dict) and "value" in node else node


def xc(check, status, values, verdict):
    return {"check": check, "status": status, "values": values, "verdict": verdict}


def cross_checks(master):
    s, D = master["state"], master["districts"]
    hd, hc, gi, mf = s["health_disasters"], s["human_capital_labour"], s["geo_infra"], s["macro_fiscal"]
    X = []
    # --- pre-existing checks ---
    a, b = val(hd, "tfr_nfhs6"), val(hc, "tfr_srs")
    X.append(xc("TFR NFHS-6 (2023-24) vs SRS (2024)", "PASS" if a and b and abs(a - b) <= 0.3 else "REVIEW", [a, b],
                "consistent (different survey designs; within 0.3)" if a and b and abs(a - b) <= 0.3 else "REVIEW"))
    g_rbi = (val(mf, "gsdp_current") or {}).get("2024-25") if isinstance(val(mf, "gsdp_current"), dict) else (mf["gsdp_current"].get("series", {}).get("2024-25"))
    g_prs = mf["fiscal_budget_2026_27"]["GSDP"]["series"]["2024-25 Actuals"]
    ok = g_rbi and abs(g_rbi / 100 - g_prs) / g_prs < 0.01
    X.append(xc("GSDP 2024-25 current: RBI HSIS (INR lakh) vs PRS budget table (INR crore)", "PASS" if ok else "INFO",
                [g_rbi / 100 if g_rbi else None, g_prs],
                "consistent within 1%" if ok else "DIFFERENT VINTAGES - RBI uses latest NSO revision; PRS uses budget-time estimate. Report RBI as primary."))
    mpi_s = val(hd, "mpi_headcount_state")
    mp = [v["mpi_headcount"]["value"] for v in D.values() if v.get("mpi_headcount", {}).get("value") is not None]
    X.append(xc("MPI headcount Bihar 2019-21: RBI table 10 vs NITI district table (district range)",
                "PASS" if mpi_s is not None and mp and min(mp) <= mpi_s <= max(mp) else "FAIL", [mpi_s, [min(mp), max(mp)]],
                "state value lies within district range"))
    pcg = [v["per_capita_gddp_current"]["value"] for v in D.values() if v.get("per_capita_gddp_current", {}).get("value")]
    pn = mf["per_capita_nsdp_current"]["series"].get("2023-24")
    X.append(xc("District per-capita GDDP 2023-24 (DES) vs state per-capita NSDP 2023-24 (RBI)",
                "PASS" if pn and min(pcg) <= pn <= max(pcg) else "REVIEW", [min(pcg), max(pcg), pn],
                "state figure lies inside district range (GDDP-based vs NSDP-based - not identical concepts)"))
    # (a) Census PCA: state vs sum of 38 districts
    st_pop = val(hc, "population_census_2011")
    pops = {d: v.get("population_census_2011", {}).get("value") for d, v in D.items()}
    tot = sum(p for p in pops.values() if p is not None)
    miss = [d for d, p in pops.items() if p is None]
    X.append(xc("(a) Census 2011 PCA: state population vs sum of 38 district populations",
                "PASS" if st_pop == 104099452 and tot == st_pop and not miss else "FAIL",
                {"state": st_pop, "sum_of_districts": tot, "districts_missing": miss, "expected_state": 104099452},
                "exact match" if tot == st_pop and not miss else f"MISMATCH diff={tot - (st_pop or 0)}"))
    # (b) NCRB causes
    f = hd.get("deaths_forces_of_nature_total_2024", {})
    bc = f.get("value") and f.get("by_cause") or {}
    csum = sum(bc.values()) if bc else None
    mf_sum = (f.get("male", 0) + f.get("female", 0) + f.get("transgender", 0)) if f else None
    sub = {"lightning": val(hd, "deaths_lightning_2024"), "heat_sun_stroke": val(hd, "deaths_heat_sunstroke_2024"),
           "exposure_to_cold": val(hd, "deaths_cold_exposure_2024"), "flood": val(hd, "deaths_flood_ncrb_2024")}
    sub_ok = all(bc.get(k) == v for k, v in sub.items()) if bc else False
    raw = (RAW / "ncrb_1ADSIPublication-2024.txt").read_text(errors="replace")
    raw_ok = bool(re.search(r"^\s*4\s+BIHAR\s+1028\s", raw, re.M)) and bool(re.search(r"^\s*4\s+BIHAR\s.*\b422\s*$", raw, re.M))
    ok = csum == 1028 and f.get("value") == 1028 and mf_sum == 1028 and sub_ok and raw_ok
    X.append(xc("(b) NCRB ADSI 2024 Table 1.9: sum of Bihar causes = 1028 (and = male+female+TG; sub-cause nodes agree; raw text line confirmed)",
                "PASS" if ok else "FAIL", {"cause_sum": csum, "headline": f.get("value"), "m+f+tg": mf_sum, "subnodes_match_by_cause": sub_ok,
                                           "raw_text_confirms_1028_and_422": raw_ok}, "exact match" if ok else "MISMATCH"))
    # (c) AAI
    ap = gi.get("airport_traffic_fy2025_26", {}).get("value") or []
    st_air = val(gi, "bihar_air_traffic_fy2025_26") or {}
    pax_sum = sum(x["pax_fy2025_26"] for x in ap)
    fr_sum = round(sum(x["freight_mt_fy2025_26"] for x in ap), 1)
    pax_st = st_air.get("passengers", {}).get("total")
    fr_st = st_air.get("freight_mt", {}).get("total")
    ok = pax_sum == pax_st == 5680678 and fr_sum == fr_st == 11887.4
    dist_pax = {d: v.get("airport_passengers_fy2025_26", {}).get("value") for d, v in D.items() if v.get("airport_passengers_fy2025_26")}
    ok_d = sum(dist_pax.values()) == pax_sum and set(dist_pax) == {x["district"] for x in ap}
    X.append(xc("(c) AAI FY2025-26: per-airport pax & freight sums = Bihar state (5,680,678 pax; 11,887.4 MT); district airport nodes agree",
                "PASS" if ok and ok_d else "FAIL",
                {"airports": [x["airport"] for x in ap], "pax_sum": pax_sum, "pax_state": pax_st, "freight_sum_mt": fr_sum,
                 "freight_state_mt": fr_st, "district_nodes_sum": sum(dist_pax.values())}, "exact match" if ok and ok_d else "MISMATCH"))
    # (d) Census vs DES literacy
    des = {r["district"]: r for r in json.loads((RAW / "des_districts_clean.json").read_text())}
    diffs = {}
    for d, v in D.items():
        c = v.get("literacy_total", {}).get("value"); r = des.get(d, {}).get("literacy_total_pct")
        if c is not None and r is not None:
            diffs[d] = round(abs(c - r), 2)
    mx = max(diffs, key=diffs.get) if diffs else None
    over = {d: x for d, x in diffs.items() if x > 0.5}
    champ = {d: x for d, x in over.items() if "Champaran" in d}
    other = {d: x for d, x in over.items() if "Champaran" not in d}
    X.append(xc("(d) Census 2011 literacy (ORGI PCA, in master) vs DES DataLab literacy per district: max abs diff (pp)",
                "PASS" if not other else "REVIEW",
                {"districts_compared": len(diffs), "max_abs_diff_pp": diffs.get(mx), "max_district": mx,
                 "n_over_0.5pp": len(over), "over_0.5pp": over, "des_literacy_missing_for": sorted(set(D) - set(diffs))},
                ("all within 0.5 pp" if not over else
                 f"{len(over)} district(s) over 0.5 pp; {len(champ)} are East/West Champaran where the DES source has the known field swap (DES superseded by Census)"
                 + ("" if not other else f"; OTHER districts need review: {other}"))))
    # (e) UDISE retention monotonic
    ret = {}
    ok = True
    for g in ("total", "boys", "girls"):
        seq = [val(hc, f"udise_retention_{lv}_{g}") for lv in ("primary_1_5", "elementary_1_8", "secondary_1_10", "higher_secondary_1_12")]
        ret[g] = seq
        ok &= all(x is not None for x in seq) and all(seq[i] >= seq[i + 1] for i in range(3))
    X.append(xc("(e) UDISE+ 2024-25 retention monotonic: primary >= elementary >= secondary >= higher secondary (Bihar)", "PASS" if ok else "FAIL", ret,
                "monotonic non-increasing for total, boys, girls" if ok else "VIOLATION"))
    # (f) heat context only
    h24 = val(hd, "deaths_heat_sunstroke_2024"); ser = val(hd, "heat_deaths_series_2018_2022") or {}
    X.append(xc("(f) Heat deaths: NCRB ADSI 2024 vs PIB/MoES 2018-22 series (CONTEXT ONLY - never fails)", "INFO",
                {"ncrb_2024": h24, "series_2018_2022": ser, "series_max": max(ser.values()) if ser else None,
                 "ratio_2024_to_series_max": round(h24 / max(ser.values()), 2) if ser and h24 else None},
                "2024 (422) is ~2x the 2018-22 peak (215, 2019) and ~4.5x its 5-yr mean; different reporting vintages/compilers, 2023 not obtained - shown as context, not trended"))
    return X


def mandatory_assertions(master):
    s, D = master["state"], master["districts"]
    hc, hd = s["human_capital_labour"], s["health_disasters"]
    rows = []
    def add(item, ok, detail): rows.append({"assertion": item, "pass": bool(ok), "detail": detail})
    ur_state = {k: m["status"] for k, m in hc.items() if k.lower().startswith("ur_")}
    add("Every state UR metric is STATE_OR_REGION_ONLY with age band + status basis", ur_state and all(v == "STATE_OR_REGION_ONLY" for v in ur_state.values()) and all(a and b for p, a, b, _ in ur_audit),
        f"{len(ur_state)} UR metrics: " + ", ".join(sorted(ur_state)))
    def all_gap(metric): return [d for d in D if D[d].get(metric, {}).get("status") != "GAP" or D[d][metric].get("value") is not None]
    for metric, label in (("unemployment_rate", "District working-age (15-59 / 18-60) unemployment rate"),
                          ("education_18_25_attainment", "District 18-25 cohort attainment"),
                          ("disaster_deaths_5yr_avg", "District lightning / heat / cold deaths (5-yr avg)")):
        bad = all_gap(metric)
        add(f"{label}: all 38 districts GAP, value null", not bad, "violations: " + (", ".join(bad) if bad else "none"))
    leaks = [p for (sc, dm, nm, st, p) in inventory if sc == "district" and DISTRICT_FORBIDDEN.search(nm) and st != "GAP"]
    add("No district node carries a UR / lightning / heat / cold / 18-25 value", not leaks, "leaks: " + (", ".join(leaks[:5]) if leaks else "none"))
    ds = [k for k in hd if k in ("deaths_lightning_2024", "deaths_heat_sunstroke_2024", "deaths_cold_exposure_2024")]
    add("Lightning / heat / cold deaths exist only as STATE_OR_REGION_ONLY (NCRB 2024)", len(ds) == 3 and all(hd[k]["status"] == "STATE_OR_REGION_ONLY" for k in ds), ", ".join(ds))
    wa = [k for k, m in hc.items() if "18_60" in k.lower() or "18-60" in str(m.get("denominator", ""))]
    add("Working-age 18-60 UR: no metric published (nearest = PLFS 15-59 usual status, state only)", not wa and "UR_15_59_usual_status" in hc, "18-60 metrics found: " + (", ".join(wa) or "none"))
    c1825 = [p for (sc, dm, nm, st, p) in inventory if re.search(r"18[-_]25", nm) and st != "GAP"]
    add("No metric labelled 18-25 carries a value (and none derived from overall literacy)", not c1825, "found: " + (", ".join(c1825) or "none"))
    lit = [k for k in hc if k.startswith("attainment_15plus")]
    add("State attainment metrics use the 15+ cohort only (not relabelled 18-25)", all("15" in (hc[k].get("denominator") or "") for k in lit), ", ".join(lit))
    return rows


def main():
    master = {"_meta": {"built": datetime.date.today().isoformat(), "gate": "citation-factcheck-auditor",
                        "schema": REQUIRED + ["page (may be null for xlsx/html)", "granularity (mandatory for STATE_OR_REGION_ONLY)"],
                        "status_values": {"VERIFIED": "parsed from a downloaded primary official document",
                                          "STATE_OR_REGION_ONLY": "published only at state level; never imputed to districts",
                                          "GAP": "no official value obtained; value null"},
                        "whitelist": list(WHITELIST) + [f"{h} (exact host)" for h in WHITELIST_EXACT_HOSTS],
                        "district_count": 38, "inputs": [f"data/{f}.json" for f in FILES]},
              "state": {}, "districts": {}, "projects_and_schemes": {}, "divisions": {}}
    names = json.loads((ROOT / "data/district_names.json").read_text())
    nm_keys = set(names["districts"])
    if nm_keys != GEO_KEYS:
        issues.append(("district_names.json", f"district key mismatch vs geojson: extra={nm_keys - GEO_KEYS}, missing={GEO_KEYS - nm_keys}"))
    if len(geo["features"]) != 38 or len(GEO_KEYS) != 38:
        issues.append(("geojson", f"geojson has {len(geo['features'])} features / {len(GEO_KEYS)} unique names (expected 38)"))
    src_meta = {}
    for f in FILES:
        d = json.loads((ROOT / f"data/{f}.json").read_text())
        src_meta[f] = d.get("_meta", {})
        keys = set(d["districts"])
        if keys != GEO_KEYS:
            issues.append((f, f"district keys mismatch: extra={keys - GEO_KEYS}, missing={GEO_KEYS - keys}"))
        master["state"][f] = walk(d["state"], f"{f}.state")
        for dist, block in d["districts"].items():
            master["districts"].setdefault(dist, {"division": block["division"], "police_district_hub": block.get("police_district_hub")})
            cleaned = walk({k: v for k, v in block.items() if k not in ("division", "police_district_hub")}, f"{f}.districts.{dist}")
            master["districts"][dist].update(cleaned)
        for g in d.get("gaps", []):
            gaps.append({"path": f"{f}.gaps", **g})
        if "projects_and_schemes" in d:
            master["projects_and_schemes"].update(walk(d["projects_and_schemes"], f"{f}.projects"))
    master["_meta"]["source_raw_defects"] = src_meta["macro_fiscal"].get("raw_source_defects", [])
    master["_meta"]["derived_inventories"] = derived_inventories
    # cross-source checks
    master["cross_source_checks"] = cross_checks(master)
    assertions = mandatory_assertions(master)
    master["_meta"]["mandatory_assertions"] = assertions
    for dv, ds in names["divisions"].items():
        master["divisions"][dv] = {"districts": ds, "n": len(ds),
                                   "note": "Division scorecards show district values side-by-side; rates are not averaged (no imputation)."}
    div_keys = {d for ds in names["divisions"].values() for d in ds}
    if div_keys != GEO_KEYS:
        issues.append(("district_names.divisions", f"division members differ from geojson: {div_keys ^ GEO_KEYS}"))
    xfail = [x["check"] for x in master["cross_source_checks"] if x["status"] == "FAIL"]
    afail = [a["assertion"] for a in assertions if not a["pass"]]
    gate_ok = (not any("mismatch" in i[1] or "differ" in i[1] or "expected 38" in i[1] for i in issues)
               and len(master["districts"]) == 38 and set(master["districts"]) == GEO_KEYS and not xfail and not afail)
    counts = Counter(st for (_, _, _, st, _) in inventory)
    uniq = {st: len({(sc, nm) for (sc, dm, nm, s2, p) in inventory if s2 == st}) for st in STATUSES}
    master["_meta"].update({"gate_passed": gate_ok, "stripped_values": [{"path": p, "reason": r} for p, r in stripped],
                            "warnings": [{"path": p, "reason": r} for p, r in issues],
                            "failed_cross_checks": xfail, "failed_assertions": afail,
                            "metric_instance_counts": dict(counts), "metric_unique_key_counts": uniq})
    (ROOT / "data/verified_master_bihar.json").write_text(json.dumps(master, indent=1, ensure_ascii=False))
    ngaps = write_gap_report(master, gate_ok, assertions, counts, uniq, src_meta)
    print(f"gate_passed={gate_ok} districts={len(master['districts'])} stripped={len(stripped)} warnings={len(issues)} gaps={ngaps}")
    print(f"metric instances: {dict(counts)} | unique metric keys: {uniq}")
    for p, r in stripped[:40]: print("  STRIPPED", p, r)
    for p, r in issues[:10]: print("  WARN", p, r)
    print(f"  ({len(issues)} warnings total; kinds: {dict(Counter(r.split(':')[0][:60] for _, r in issues))})")
    for x in master["cross_source_checks"]:
        print(f"  XCHECK [{x['status']}] {x['check']}\n      -> {json.dumps(x['values'], ensure_ascii=False)[:400]} | {x['verdict']}")
    for a in assertions: print(f"  ASSERT [{'PASS' if a['pass'] else 'FAIL'}] {a['assertion']} ({a['detail'][:100]})")
    sys.exit(0 if gate_ok else 1)


def md(s): return str(s).replace("|", "/").replace("\n", " ")


def write_gap_report(master, gate_ok, assertions, counts, uniq, src_meta):
    by_metric = {}
    for g in gaps:
        key = g.get("metric") or g["path"].split(".")[-1]
        e = by_metric.setdefault(key, {"granularity": g.get("intended_granularity"), "what": g.get("what_exists"), "reason": g.get("reason"),
                                       "source": g.get("recommended_source"), "districts": set(), "paths": set()})
        m = re.search(r"\.districts\.([^.]+)\.", g["path"] + ".")
        if m: e["districts"].add(m.group(1))
        else: e["paths"].add(g["path"])
    p1 = json.loads((RAW / "phase1_gaps.json").read_text())["gaps"]
    gf = json.loads((RAW / "gapfill_2026.json").read_text()) if (RAW / "gapfill_2026.json").exists() else {}
    S, D = master["state"], master["districts"]
    hc, hd, gi = S["human_capital_labour"], S["health_disasters"], S["geo_infra"]
    today = master["_meta"]["built"]
    L = ["# Data Gaps Audit - Bihar Polycentric Transformation (Vision 2047)", "",
         f"_Generated by `scripts/wave2_gatekeeper.py` on {today}. Gate passed: **{gate_ok}**._", "",
         "Rule applied: no district value is ever guessed, interpolated, or scaled from a state figure. Where a metric is published only at",
         "state level it is stored once at state level with `status: STATE_OR_REGION_ONLY`; districts show *no data* on the map.",
         "Every number below is either parsed from a downloaded primary official document (VERIFIED), a state/region-only official figure, or a logged GAP.", "",
         "## 0. Metric status summary", "",
         "| Status | Metric instances (state + 38 districts + projects) | Unique metric keys |", "|---|---|---|"]
    for st in STATUSES:
        L.append(f"| {st} | {counts.get(st, 0)} | {uniq[st]} |")
    L += ["", f"GAP rows in section 1 (collapsed by metric): {len(by_metric)}. Derived inventories excluded from counts: {len(derived_inventories)}.", "",
          "## 1. Metrics with no official value obtained (`GAP`)", "",
          "| Metric | Intended granularity | Districts affected | What exists | Why missing | Official source to obtain it |", "|---|---|---|---|---|---|"]
    for k, e in sorted(by_metric.items(), key=lambda kv: (-len(kv[1]["districts"]), kv[0])):
        n = len(e["districts"])
        scope = "all 38" if n == 38 else (", ".join(sorted(e["districts"])) if n else "- (state/region-level gap)")
        L.append(f"| {md(k)} | {md(e['granularity'] or '')} | {md(scope)} | {md(e['what'] or '')} | {md(e['reason'] or '')} | {md(e['source'] or '')} |")
    L += ["", "## 2. Metrics available only at state / region level (`STATE_OR_REGION_ONLY`)", "",
          "| Domain | Metric | Value | Year | Denominator | Source |", "|---|---|---|---|---|---|"]
    for dom, blk in S.items():
        for k, m in blk.items():
            if isinstance(m, dict) and m.get("status") == "STATE_OR_REGION_ONLY":
                v = m["value"]
                val_s = "(structured series)" if isinstance(v, (dict, list)) else f"{v} {m['unit']}"
                pg = m.get("page"); pg_s = f"p.{pg}" if pg is not None else "page n/a (spreadsheet/html)"
                L.append(f"| {dom} | {k} | {md(val_s)} | {md(m['year'])} | {md(m['denominator'])} | [{md(m['source_org'])}]({m['url']}) {md(pg_s)} |")
    L += ["", "## 3. Denominator precision and mandatory STATE_OR_REGION_ONLY / GAP assertions", "",
          "| Assertion | Result | Detail |", "|---|---|---|"]
    for a in assertions:
        L.append(f"| {md(a['assertion'])} | {'PASS' if a['pass'] else '**FAIL**'} | {md(a['detail'])} |")
    L += ["", "Unemployment metrics audited (age band + status basis both required):", "",
          "| Metric path | Age band found | Status basis found |", "|---|---|---|"]
    for p, a, b, _ in ur_audit:
        L.append(f"| `{p}` | {a} | {b} |")
    L += ["", "Working-age 18-60 unemployment, district lightning/heat deaths and district 18-25 cohort attainment are **never** given a district value:",
          "state-level proxies (PLFS 15-59 ps+ss; NCRB ADSI 2024 deaths; PLFS 15+ attainment) are `STATE_OR_REGION_ONLY` and the 38 district nodes are `GAP`. "
          "PLFS 15+ attainment is not an 18-25 cohort and is not relabelled as one.", ""]
    # ---- closed gaps ----
    pop = lambda n: D.get(n, {}).get("population_census_2011", {}).get("value")
    fn = hd.get("deaths_forces_of_nature_total_2024", {})
    hs = hd.get("heat_deaths_series_2018_2022", {}).get("value", {})
    ap = gi.get("airport_traffic_fy2025_26", {}).get("value", [])
    st_air = gi.get("bihar_air_traffic_fy2025_26", {}).get("value", {})
    nudise = sum(1 for k in hc if k.startswith("udise_"))
    L += [f"## 4. Gaps closed on {today}", "",
          "| Gap | Closed by | Verified result in master | Residual gap |", "|---|---|---|---|",
          f"| Census-2011 fields for East & West Champaran (DES fields swapped) | ORGI Census 2011 PCA workbook (censusindia.gov.in), all 38 districts + state | East Champaran pop {pop('East Champaran')}, West Champaran pop {pop('West Champaran')}; 38 district sum = {sum(v.get('population_census_2011', {}).get('value') or 0 for v in D.values())} = state {hc.get('population_census_2011', {}).get('value')} (cross-check (a)) | Population/literacy/urban/SC/ST/sex-ratio/work-participation closed for all 38 districts (Census supersedes DES). **Champaran geo_area_sqkm / density remain GAP** (see section 1; PCA workbook carries no area) |",
          f"| State accidental deaths from forces of nature (lightning, heat, cold, flood) | NCRB ADSI 2024 Table 1.9 (ncrb.mha.gov.in) | Bihar total {fn.get('value')} (lightning {val(hd, 'deaths_lightning_2024')}, heat/sun-stroke {val(hd, 'deaths_heat_sunstroke_2024')}, cold {val(hd, 'deaths_cold_exposure_2024')}, flood {val(hd, 'deaths_flood_ncrb_2024')}); cause sum checked = 1028 (cross-check (b)) | **District split still unavailable** - state values never apportioned |",
          f"| Heat-death history | PIB PRID 2158403 Annexure-1 (MoES / NCRB), Parliament answer 20 Aug 2025 | 2018-22 series {hs}; 5-yr mean 93.4 is COMPUTED (not published) | 2023 not obtained; district split unavailable |",
          f"| UDISE+ GER / dropout / transition / retention / PTR | UDISE+ 2024-25 booklet (dashboard.udiseplus.gov.in) | {nudise} state metrics (each with India comparator where published); retention monotonic (cross-check (e)) | District dropout/GER unavailable (booklet is state-level); district PTR remains DES |",
          f"| Airport-wise traffic | AAI Traffic News Mar-2026 Annexures III-C, IV-C, VI-B (aaimgmt.aai.aero.in) | {', '.join(x['airport'] + ' ' + format(x['pax_fy2025_26'], ',') for x in ap)}; state total {st_air.get('passengers', {}).get('total'):,} pax / {st_air.get('freight_mt', {}).get('total')} MT (cross-check (c)) | Runway length, ICAO code, terminal capacity (MPPA) still GAP; district airport nodes exist only for Patna, Gaya, Darbhanga, Purnia |", ""]
    closed = [g for g in p1 if str(g.get("status", "")).startswith("CLOSED")]
    L += ["Phase-1 register entries closed:", ""] + [f"- **{g['item']}** - {g['status']}" for g in closed] + [""]
    open_ = [g for g in p1 if not str(g.get("status", "")).startswith("CLOSED")]
    L += ["## 5. Still-open acquisition gaps (from `data/raw_extracted/phase1_gaps.json`)", "", "| Item | Reason | Mitigation / status |", "|---|---|---|"]
    for g in open_:
        L.append(f"| {md(g['item'])} | {md(g.get('reason', ''))} | {md(g.get('mitigation') or g.get('status') or '')} |")
    L += ["", "## 6. Raw-source defects & rejected figures", "",
          "| Item | Detail | Handling |", "|---|---|---|"]
    for d in master["_meta"].get("source_raw_defects", []):
        L.append(f"| DES `{pathlib.Path(d['file']).name}` cross-contamination ({', '.join(d['districts_affected'])}) | {md(d['defect'])} | {md(d['resolution'])}. {md(d.get('action_for_other_agents', ''))} |")
    nw = gi.get("nw1_cargo", {})
    L += [f"| PIB Annexure-II NW-1 cargo 2025-26 = 84.78 Mt (pib_doc2026729936101_waterways.txt:52) | ~5x jump vs {nw.get('value')} Mt in 2024-25, not corroborated by MoPSW IWT statistics | **Not used.** Master carries only the MoPSW 2024-25 value (whole NW-1, not Bihar-only). Flagged, not averaged or substituted |",
          "| budget.bihar.gov.in (Bihar Economic Survey 2025-26) | Serves an EXPIRED TLS certificate | **Not bypassed** (no insecure fetch). Only unofficial copies exist (rejected). State macro series taken from RBI HSIS / PRS instead |",
          "| DES 'State Domestic Product of Bihar 2011-12 to 2024-25 (Quick)' | 115 MB image-only PDF (CorelDRAW curves), no text layer, no OCR engine | **Discarded.** No values read from it; RBI HSIS used |",
          "| DES DataLab East/West Champaran Census-2011 population, area & literacy swapped | Detected via implied-population test | DES fields nulled in Wave 1; Census PCA values now used for all 38 districts |",
          "| DES DataLab map: Khagaria shape requests Munger's record; Begusarai shape returned Banka's | Same UI-scrape defect family | Re-fetched every district by its own DES code; response `districtName` used as key |",
          "| NITI MPI 2023 p.108: hidden Assam layer overlaps Bihar table | Text-layout artefact | Rows separated by glyph position; each value cross-checked against p.106 chart |",
          "| RBI HSIS 'Agriculture' GSVA = crops only | Label mismatch | Relabelled `gsva_crops_current`; residual explicit |",
          "| DMD flood report: table label merged into district list | Text-layout artefact | Label removed; 23/23 districts recovered |",
          "| AAI host `aaimgmt.aai.aero.in` | Not on `aai.aero`; an `aai.aero.in` subdomain | Whitelisted as an EXACT host only; **human confirmation recommended** that it is AAI's official Traffic News host |",
          "| PRS Legislative Research budget tables | Secondary reproduction of Bihar budget documents (warnings in section 8) | Accepted per Wave-1 design; replace with budget.bihar.gov.in when its TLS certificate is fixed |", ""]
    L += ["## 7. Values stripped by the gate", ""]
    L += [f"- `{s['path']}` - {s['reason']}" for s in master["_meta"]["stripped_values"]] or ["- none"]
    if derived_inventories:
        L += ["", "Non-metric derived inventories moved to `_meta.derived_inventories` (no numbers, no URL, excluded from counts): " + ", ".join(f"`{d['path']}`" for d in derived_inventories)]
    wc = Counter(w["reason"] for w in master["_meta"]["warnings"])
    L += ["", "## 8. Warnings", ""]
    L += [f"- {n} x {r}" for r, n in wc.most_common()] or ["- none"]
    L += ["", "## 9. Cross-source consistency checks", ""]
    for x in master["cross_source_checks"]:
        L.append(f"- **[{x['status']}] {x['check']}**: `{json.dumps(x['values'], ensure_ascii=False)}` -> {x['verdict']}")
    (ROOT / "reports/data_gaps_audit.md").write_text("\n".join(L) + "\n")
    return len(by_metric)


if __name__ == "__main__":
    main()
