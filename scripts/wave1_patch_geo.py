#!/usr/bin/env python3
"""Wave-1 patch for data/geo_infra.json (geo-infra-logistics-auditor). Idempotent.

Run:  scripts/safe.sh .venv/bin/python -I scripts/wave1_patch_geo.py

1. state.airport_traffic_fy2025_26 + state.bihar_air_traffic_fy2025_26 (AAI Traffic News Mar-2026)
2. district-level airport_passengers_fy2025_26 / air_freight_mt_fy2025_26 for the 4 host districts only
3. GAP: runway length / ICAO code / MPPA (official AAI aerodrome data not obtained)
4. NW-1 / NW-37 wording + units audit with line evidence ("verified_against")
5. _meta.patched_by + change list
Values are read from data/raw_extracted/gapfill_2026.json and re-confirmed against the raw AAI text files.
"""
import json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw_extracted"
OUT = ROOT / "data" / "geo_infra.json"

geo = json.loads(OUT.read_text(encoding="utf-8"))
gap = json.loads((RAW / "gapfill_2026.json").read_text(encoding="utf-8"))["aai_traffic_fy2025_26"]
names = json.loads((ROOT / "data" / "district_names.json").read_text(encoding="utf-8"))
district_keys_before = list(geo["districts"].keys())

AAI = "Airports Authority of India"
PAX_DOC = "Traffic News March 2026 - Annexure III-C (total passengers, April-March FY 2025-26 vs FY 2024-25)"
FRT_DOC = "Traffic News March 2026 - Annexure IV-C (total freight, metric tonnes, April-March FY 2025-26 vs FY 2024-25)"
ST_DOC = "Traffic News March 2026 - Annexure VI-B (State/UT, April-March 2025-26)"
PAGE_NOTE = "page = page within the annexure PDF extract (annexure PDFs were obtained separately)"

# airport -> (canonical district key, name in AAI annex text)
AIRPORTS = {
    "Patna": ("Patna", "PATNA"),
    "Gaya": ("Gaya", "GAYA"),
    "Darbhanga": ("Darbhanga", "DARBHANGA"),
    "Purnea": ("Purnia", "PURNEA"),   # airport spelt Purnea by AAI; district canonical name Purnia
}
ORDER = ["Patna", "Darbhanga", "Gaya", "Purnea"]
PAGES = {"pax": {"Patna": 5, "Gaya": 5, "Darbhanga": 6, "Purnea": 6},
         "frt": {"Patna": 5, "Gaya": 5, "Darbhanga": 6, "Purnea": 6}}


# ---------------------------------------------------------------- helpers
def norm(s):
    return " ".join(s.split())


def find_line(path, pattern, after=None):
    """Return (1-based line number, normalised text) of first regex match, after the line matching `after`."""
    lines = (RAW / path).read_text(encoding="utf-8", errors="replace").split("\n")
    start = 0
    if after:
        for i, l in enumerate(lines):
            if re.search(after, l):
                start = i
                break
        else:
            raise AssertionError(f"{path}: anchor {after!r} not found")
    for i in range(start, len(lines)):
        if re.search(pattern, lines[i]):
            return i + 1, norm(lines[i])
    raise AssertionError(f"{path}: pattern {pattern!r} not found")


def evidence(path, pattern, after=None):
    n, txt = find_line(path, pattern, after)
    return {"file": f"data/raw_extracted/{path}", "line": n, "text": txt[:240]}


def cite(value, unit, year, denominator, doc, url, page, status, granularity, **extra):
    d = {"value": value, "unit": unit, "year": year, "denominator": denominator,
         "source_org": AAI, "document": doc, "url": url, "page": page, "status": status}
    if status == "STATE_OR_REGION_ONLY":
        d["granularity"] = granularity
    elif granularity:
        d["granularity"] = granularity
    d.update(extra)
    return d


def tail_numbers(line, n=6):
    return line.split()[-n:]


def raw_confirm(kind, airport):
    """Re-read FY values from the raw AAI annex text (III-C / IV-C) and check against gapfill json."""
    if kind == "pax":
        f, anchor, src = "aai_traffic_mar2026_annex3_pax.txt", r"ANNEXURE-III C", gap["passengers"]
    else:
        f, anchor, src = "aai_traffic_mar2026_annex4_freight.txt", r"ANNEXURE-IV C", gap["freight_mt"]
    ln, txt = find_line(f, r"\b" + AIRPORTS[airport][1] + r"\b", after=anchor)
    t = tail_numbers(txt)          # [mar26, mar25, yoy_mar, fy26, fy25, yoy_fy]
    fy26, fy25 = float(t[3]), float(t[4])
    assert fy26 == src[airport]["fy_2025_26"] and fy25 == src[airport]["fy_2024_25"], (kind, airport, t)
    return {"file": f"data/raw_extracted/{f}", "line": ln, "text": txt}, t[5]


def yoy(cur, prev):
    return None if prev in (0, 0.0) else round((cur / prev - 1) * 100, 1)


# ---------------------------------------------------------------- 1. state airport traffic
per_airport = []
sum_pax = 0.0
sum_frt = 0.0
published_yoy_check = {}
for a in ORDER:
    ev_p, yoy_pub = raw_confirm("pax", a)
    ev_f, _ = raw_confirm("frt", a)
    p, f = gap["passengers"][a], gap["freight_mt"][a]
    g = yoy(p["fy_2025_26"], p["fy_2024_25"])
    if g is not None:   # computed value must agree with AAI's own printed YoY %
        assert abs(g - float(yoy_pub.rstrip("%"))) < 0.051, (a, g, yoy_pub)
    published_yoy_check[a] = yoy_pub
    sum_pax += p["fy_2025_26"]
    sum_frt += f["fy_2025_26"]
    per_airport.append({
        "airport": a,
        "district": AIRPORTS[a][0],
        "pax_fy2025_26": int(p["fy_2025_26"]),
        "pax_fy2024_25": int(p["fy_2024_25"]),
        "pax_yoy_growth_pct": g,
        "pax_yoy_note": ("computed = (FY25-26 / FY24-25 - 1) x 100 from the two published values; "
                         f"AAI prints {yoy_pub}" if g is not None else
                         "not computable: airport opened 15.09.2025 (MoCA AR 2025); FY2024-25 traffic = 0 as published"),
        "freight_mt_fy2025_26": f["fy_2025_26"],
        "freight_mt_fy2024_25": f["fy_2024_25"],
        "verified_against": [ev_p, ev_f],
    })
assert sum_pax == gap["bihar_state_fy2025_26"]["pax_total"] == 5680678.0, sum_pax
assert round(sum_frt, 1) == gap["bihar_state_fy2025_26"]["frt_total"] == 11887.4, sum_frt

geo["state"]["airport_traffic_fy2025_26"] = cite(
    per_airport, "passengers (nos., arrival+departure, total = intl+dom); freight in metric tonnes (MT)",
    "FY 2025-26 (April 2025-March 2026) vs FY 2024-25",
    "total passengers (Annexure III-C) and total freight in MT (Annexure IV-C) handled at each AAI airport in Bihar",
    PAX_DOC + "; " + FRT_DOC, gap["url_pax"], 5, "STATE_OR_REGION_ONLY", "airport (facility-level, 4 AAI airports in Bihar)",
    url_freight=gap["url_freight"], page_note=PAGE_NOTE + "; passengers p.5-6, freight p.5-6",
    sum_check={"per_airport_pax_sum": int(sum_pax), "annexure_VI_B_bihar_pax_total": 5680678,
               "per_airport_freight_sum_mt": round(sum_frt, 1), "annexure_VI_B_bihar_freight_total_mt": 11887.4},
    note="Passenger counts are airport throughput, not district-resident travel. Purnea opened 15.09.2025 so FY25-26 is a part-year figure.")

b = gap["bihar_state_fy2025_26"]
state_ev = [evidence("aai_traffic_mar2026_annex6_state.txt", r"BIHAR", after=r"ANNEXURE-VI B")]
assert (b["mov_total"], b["pax_intl"], b["pax_dom"], b["pax_total"], b["frt_total"]) == (40771.0, 91104.0, 5589574.0, 5680678.0, 11887.4)
assert state_ev[0]["text"].split()[-9:] == ["933", "39838", "40771", "91104", "5589574", "5680678", "0.0", "11887.4", "11887.4"], state_ev
geo["state"]["bihar_air_traffic_fy2025_26"] = cite(
    {"aircraft_movements": {"international": int(b["mov_intl"]), "domestic": int(b["mov_dom"]), "total": int(b["mov_total"])},
     "passengers": {"international": int(b["pax_intl"]), "domestic": int(b["pax_dom"]), "total": int(b["pax_total"])},
     "freight_mt": {"international": b["frt_intl"], "domestic": b["frt_dom"], "total": b["frt_total"]}},
    "aircraft movements (nos.); passengers (nos.); freight (metric tonnes)", "FY 2025-26 (April 2025-March 2026)",
    "all AAI airports in Bihar (Patna, Gaya, Darbhanga, Purnea), State/UT aggregate",
    ST_DOC, gap["url_state"], 2, "STATE_OR_REGION_ONLY", "state (Bihar)",
    page_note=PAGE_NOTE, verified_against=state_ev,
    note="Per-airport passenger sum (airport_traffic_fy2025_26) equals this state total (5,680,678).")

# ---------------------------------------------------------------- 2. host-district metrics
HOST = {AIRPORTS[a][0]: a for a in ORDER}
assert set(HOST) <= set(geo["districts"]), set(HOST) - set(geo["districts"])
for dname, dd in geo["districts"].items():
    for k in ("airport_passengers_fy2025_26", "air_freight_mt_fy2025_26"):
        dd.pop(k, None)           # idempotent: rebuild from scratch; non-host districts get nothing
for dname, a in HOST.items():
    p, f = gap["passengers"][a], gap["freight_mt"][a]
    note = f"{a} airport (AAI) is located in {dname} district; traffic is airport throughput, not district-resident travel."
    geo["districts"][dname]["airport_passengers_fy2025_26"] = cite(
        int(p["fy_2025_26"]), "passengers (nos., arrival+departure)", "FY 2025-26 (April 2025-March 2026)",
        f"total passengers (intl+dom) handled at {a} airport", PAX_DOC, gap["url_pax"], PAGES["pax"][a],
        "VERIFIED", "airport located in district", airport=a, note=note + (" Part-year: airport opened 15.09.2025." if a == "Purnea" else ""),
        page_note=PAGE_NOTE)
    geo["districts"][dname]["air_freight_mt_fy2025_26"] = cite(
        f["fy_2025_26"], "metric_tonnes", "FY 2025-26 (April 2025-March 2026)",
        f"total freight (intl+dom) handled at {a} airport", FRT_DOC, gap["url_freight"], PAGES["frt"][a],
        "VERIFIED", "airport located in district", airport=a,
        note=note + (" AAI publishes 0.0 MT for this airport." if f["fy_2025_26"] == 0 else ""), page_note=PAGE_NOTE)

# ---------------------------------------------------------------- 3. airports note + GAP
geo["state"]["airports"]["note"] = (
    "Status facts only. Runway lengths, ICAO aerodrome codes and terminal capacity (MPPA) NOT in obtained documents - "
    "Wave 3 must label any such figure as a design proposal. Official traffic: see airport_traffic_fy2025_26 and district "
    "airport_passengers_fy2025_26. Bihta designed capacity (50 lakh passengers) is the only official capacity figure (PIB).")
geo["gaps"] = [g for g in geo["gaps"] if not g.get("metric", "").startswith("Airport runway length")]
geo["gaps"].append({
    "value": None, "status": "GAP",
    "metric": "Airport runway length, ICAO aerodrome code, terminal capacity (MPPA), catchment",
    "intended_granularity": "facility",
    "reason": ("Official AAI aerodrome data (AIP India / aerodrome fact sheets) not obtained. Traffic (pax, freight) is now VERIFIED "
               "from AAI Traffic News Mar-2026. The only official capacity figure in obtained documents is Bihta's designed capacity "
               "of 50 lakh passengers (PIB). Any other runway/MPPA/ICAO figure in Wave 3 must be labelled a design proposal."),
    "recommended_source": "AAI AIP India (aim-india.aai.aero); AAI aerodrome pages aai.aero"})

# ---------------------------------------------------------------- 4. NW-1 / NW-37 audit
SH = "shipmin_iwt_statistics_2024_25.txt"
PIB = "pib_doc2026729936101_waterways.txt"
S = geo["state"]

lad = S["nw1_lad_bihar_stretches"]
lad_vals = {x["stretch"]: x["lad_m"] for x in lad["value"]}
assert lad_vals == {"Kahalgaon to Sultanganj": 3.0, "Sultanganj to Mahendrapur": 3.0, "Mahendrapur to Barh": 3.0,
                    "Barh to Digha": 2.5, "Digha to Majhaua": 2.5}
lad["verified_against"] = [
    evidence(SH, r"Kahalgaon to Sultanganj\s+3\.0"),
    evidence(SH, r"Sultanganj to Mahendrapur\s+3\.0"),
    evidence(SH, r"Mahendrapur to Barh\s+3\.0"),
    evidence(SH, r"Barh to Digha\s+2\.5"),
    evidence(SH, r"Digha to Majhaua\s+2\.5"),
    evidence(SH, r"Haldia . Barh stretch for 3 meter"),
    evidence(SH, r"Barh . Ghazipur stretch for 2\.5 meter"),
]
lad.update({
    "unit": "metres",
    "denominator": ("channel depth in metres per NW-1 stretch in Bihar, as listed in MoPSW Table 1.2 (Bihar block, column 'Depth (Meters)'); "
                    "the same document's fairway section (p.38) states the target least assured/available depth (LAD) as 3 m Haldia-Barh "
                    "and 2.5 m Barh-Ghazipur. Target/maintained depth, not a surveyed depth."),
    "year": "2024-25 (infrastructure as on 31.03.2025)",
    "note": "lad_m = depth in metres. Table 1.2 is headed 'State Waterways' but the Bihar rows are the NW-1 stretches (Kahalgaon-Majhaua)."})

term = S["nw1_terminals_bihar"]
term["verified_against"] = [
    evidence(SH, r"Bhagalpur \(Ch\.715km\)\s+450"),
    evidence(SH, r"Patna \(Gaighat\) \(Ch\. 955km\.\)\s+1800"),
    evidence(SH, r"IMT Kalughat \(Ch\. 973km\.\)\s+3000"),
    evidence(SH, r"77000"),
    evidence(SH, r"inaugrated on 15\.02\.2024"),
]
term.update({
    "unit": "list (chainage in km along NW-1; capacity in TEU per annum)",
    "year": "2024-25 (as on 31.03.2025)",
    "denominator": "IWAI terminals/jetties in Bihar listed in MoPSW Table 1.2; chainage_km = distance along NW-1 as printed 'Ch.'; "
                   "capacity_teu_per_annum = container handling capacity (TEU/annum) printed for IMT Kalughat only"})

cargo = S["nw1_cargo"]
cargo["verified_against"] = [
    evidence(SH, r"NW 1\s+13\.17\s+12\.82\s+16\.38"),
    evidence(SH, r"freight movement on NW-1 was 16\.38 Million Tonne in 2024-25"),
    evidence(PIB, r"NW-1 \[Ganga-Bhagirathi-Hooghly.*10\.93\s+13\.17\s+12\.82\s+16\.38"),
]
cargo.update({
    "unit": "million_tonnes",
    "year": "2024-25 (financial year)",
    "denominator": "cargo moved on the whole of NW-1 (Ganga-Bhagirathi-Hooghly, Haldia-Prayagraj/Allahabad), million tonnes; "
                   "NOT Bihar-specific (no Bihar-only split in obtained documents)",
    "granularity": "national waterway NW-1 (West Bengal-Bihar-Uttar Pradesh); not Bihar-only",
    "prior_year_2023_24": 12.82,
    "prior_year_2023_24_unit": "million_tonnes",
    "note": ("PIB Annexure-II also prints 84.78 (million tonnes) for NW-1 in 2025-26, a ~5x jump not corroborated by MoPSW "
             "statistics; it is NOT used here (flag for Wave 2).")})
cargo["verified_against"].append(evidence(PIB, r"NW-1 \[Ganga-Bhagirathi-Hooghly.*84\.78"))

nw37 = S["nw37_gandak_jetties"]
nw37["verified_against"] = [
    evidence(PIB, r"2 Jetties on NW-37 in Bihar have been established"),
    evidence(SH, r"37 NW37\s+295\.700\s+GANDAK RIVER\s+Bihar\(255\.8km\)"),
]
nw37.update({
    "value": "2 jetties established on NW-37 (Gandak river) in Bihar (PIB text: '2 Jetties on NW-37 in Bihar have been established'; "
             "type of jetty not stated in source)",
    "count": 2,
    "unit": "text (count of jetties = 2)",
    "year": "2026 (PIB background document, Jul 2026; as-of date not stated)",
    "denominator": "number of jetties on NW-37 in Bihar as stated; NW-37 = Gandak river, 295.7 km total, of which 255.8 km in Bihar (MoPSW)",
    "note": "Earlier wording said 'community jetties'; the PIB source does not say 'community', so the qualifier was removed."})

# ---------------------------------------------------------------- 5. _meta
meta = geo["_meta"]
meta["patched_by"] = "scripts/wave1_patch_geo.py (geo-infra-logistics-auditor, Wave-1 patch)"
meta["patched"] = "2026-12-14"
meta["patch_changes"] = [
    "ADDED state.airport_traffic_fy2025_26 (per-airport pax FY25-26/FY24-25, YoY% computed, freight MT; AAI Annexure III-C/IV-C)",
    "ADDED state.bihar_air_traffic_fy2025_26 (AAI Annexure VI-B: movements, pax intl/dom/total, freight)",
    "ADDED districts.{Patna,Gaya,Darbhanga,Purnia}.airport_passengers_fy2025_26 and air_freight_mt_fy2025_26 (VERIFIED, airport located in district); other 34 districts intentionally have no value",
    "KEPT/REWORDED GAP: airport runway length, ICAO code, terminal capacity (MPPA); Bihta 50 lakh pax is the only official capacity figure (PIB)",
    "AUDITED nw1_lad_bihar_stretches, nw1_terminals_bihar, nw1_cargo, nw37_gandak_jetties: units/denominators made explicit, verified_against line evidence added",
    "FIXED nw1_cargo granularity (whole NW-1, not 'state (Bihar)') and nw37 wording (removed unsupported 'community')",
]

# ---------------------------------------------------------------- integrity + write
assert list(geo["districts"].keys()) == district_keys_before and len(district_keys_before) == 38
assert set(district_keys_before) == set(names if isinstance(names, list) else names.get("districts", names))
OUT.write_text(json.dumps(geo, indent=1, ensure_ascii=False), encoding="utf-8")
print("OK  districts:", len(geo["districts"]), " pax sum:", int(sum_pax), " freight sum MT:", round(sum_frt, 1))
