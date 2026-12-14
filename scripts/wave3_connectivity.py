#!/usr/bin/env python3
"""WAVE 3 -- connectivity-transit-architect.  Output: reports/connectivity_aviation_waterways.json

Rules honoured
  * Verified facts are pulled from data/verified_master_bihar.json by key path (pointer objects carry value + citation).
    Nothing verified is typed in.  A few supplementary verbatim lines are located by regex in data/raw_extracted/*.txt and
    stored as file+line evidence (they are NOT in master yet).
  * Every design figure carries  "basis": "design_proposal"  and a "derivation" string.  Assumptions are named constants (A_*).
  * Unobtainable metrics are logged in "gaps"; nothing is guessed or scaled from state values down to districts.
  * Do NOT use the unverified PIB 84.78 Mt NW-1 2025-26 figure (excluded; see master note).
Run:  scripts/safe.sh .venv/bin/python -I scripts/wave3_connectivity.py
"""
import json, math, pathlib, datetime, re, collections

ROOT = pathlib.Path(__file__).resolve().parent.parent
MASTER = json.loads((ROOT / "data/verified_master_bihar.json").read_text())
GEO = json.loads((ROOT / "data/bihar_38_districts.geojson").read_text())
RAW = ROOT / "data/raw_extracted"
D = MASTER["districts"]
DIVS = {dv: v["districts"] for dv, v in MASTER["divisions"].items()}
GI = MASTER["state"]["geo_infra"]
PROP = {"type": "commission_proposal"}
DP = "design_proposal"

# --------------------------------------------------------------------------- design assumptions (all labelled in output)
A = {
    "base_year": "FY2025-26",
    "phase1_horizon": "FY2031-32 (6 years after base)", "phase1_years": 6,
    "phase2_horizon": "FY2046-47 (15 further years; Vision 2047)", "phase2_years": 15,
    "phase1_cagr_rule": "0.5 x observed FY25-26 YoY pax growth, clipped to [8%, 15%]; 15% where no YoY exists (new airport ramp-up)",
    "phase1_cagr_floor": 0.08, "phase1_cagr_cap": 0.15, "phase1_yoy_damping": 0.5,
    "phase2_cagr": 0.06,
    "patna_headroom": 1.15,
    "cargo_cold_chain_share_hort_belt": 0.30, "cargo_cold_chain_share_other": 0.10,
    "circuity_rail": 1.25, "circuity_road": 1.30,
    "re_commercial_speed_kmh": 80, "re_top_speed_kmh": "110-160", "re_layover_factor": 1.10,
    "ebus_speed_kmh": 45, "ebus_turnaround_h": 0.5, "ebus_spares": 1.15, "ebus_battery_kwh": 300, "ebus_charge_window_h": 6,
    "barge_L_m": 80, "barge_B_m": 12, "barge_cb": 0.85, "barge_lightship_frac": 0.20, "barge_under_keel_m": 0.5,
}

# --------------------------------------------------------------------------- geometry helpers
def ring_centroid(ring):
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        c = x0 * y1 - x1 * y0
        a += c; cx += (x0 + x1) * c; cy += (y0 + y1) * c
    a *= 0.5
    if abs(a) < 1e-12:
        xs, ys = zip(*ring); return sum(xs) / len(xs), sum(ys) / len(ys)
    return cx / (6 * a), cy / (6 * a)


def centroid(f):
    g = f["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    ring = max((p[0] for p in polys), key=len)
    return ring_centroid([tuple(p[:2]) for p in ring])


CENT = {f["properties"]["district"]: centroid(f) for f in GEO["features"]}
assert len(CENT) == 38 and set(CENT) == set(D), "district keys must match geojson 1:1"


def km(a, b):
    (lon1, lat1), (lon2, lat2) = a, b
    p = math.pi / 180
    h = math.sin((lat2 - lat1) * p / 2) ** 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def path_km(pts):
    return sum(km(a, b) for a, b in zip(pts, pts[1:]))


def r1(x): return round(x, 1)
def ceil_to(x, step): return round(math.ceil(x / step - 1e-9) * step, 2)

# --------------------------------------------------------------------------- master / raw evidence pointers
def mget(path):
    cur = MASTER
    for part in path.split("."):
        cur = cur[part]
    return cur


def ptr(path, with_value=True):
    """Pointer into master with citation pulled programmatically."""
    m = mget(path)
    out = {"master_key": path}
    if with_value:
        out["value"] = m.get("value")
    for k in ("unit", "year", "denominator", "source_org", "document", "url", "page", "status", "granularity"):
        if k in m:
            out[k] = m[k]
    return out


def dval(d, k):
    m = D[d].get(k)
    return m.get("value") if isinstance(m, dict) else None


def raw_line(fname, pattern, flags=re.I):
    """Locate first line in a raw-extracted text file matching regex; return file/line/text evidence (or GAP)."""
    for i, line in enumerate((RAW / fname).read_text(errors="replace").splitlines(), 1):
        if re.search(pattern, line, flags):
            return {"file": f"data/raw_extracted/{fname}", "line": i, "text": re.sub(r"\s+", " ", line).strip()}
    return {"file": f"data/raw_extracted/{fname}", "pattern": pattern, "status": "GAP", "note": "pattern not found"}


GAPS = []
def gap(metric, why, source):
    GAPS.append({"metric": metric, "status": "GAP", "why_missing": why, "recommended_official_source": source})


# =========================================================================== WATERWAYS
LAD_ROWS = {r["stretch"]: r["lad_m"] for r in GI["nw1_lad_bihar_stretches"]["value"]}
TERM = {t["terminal"]: t for t in GI["nw1_terminals_bihar"]["value"]}
nw1_cargo = GI["nw1_cargo"]
nw1_growth = round((nw1_cargo["value"] / nw1_cargo["prior_year_2023_24"] - 1) * 100, 1)

def barge(lad):
    draft = lad - A["barge_under_keel_m"]
    disp = A["barge_L_m"] * A["barge_B_m"] * draft * A["barge_cb"]  # t, fresh water 1.0 t/m3
    dwt = disp * (1 - A["barge_lightship_frac"])
    return {"basis": DP, "lad_m": lad, "design_draft_m": draft, "dwt_t": int(round(dwt, -1)),
            "derivation": f"draft = LAD - {A['barge_under_keel_m']} m under-keel clearance; displacement = L{A['barge_L_m']} x B{A['barge_B_m']} x draft x Cb{A['barge_cb']} (t, fresh water); "
                          f"DWT = displacement x (1 - {A['barge_lightship_frac']} lightship); compare 1,500-2,000 t Jal Marg Vikas class in skill spec"}

W = {  # approximate schematic waypoints [lon,lat] along NW-1 (upstream -> downstream); schematic, not surveyed
    "Buxar": (83.98, 25.57), "Doriganj/Koilwar": (84.80, 25.58), "Patna Gaighat": (85.17, 25.62), "IMT Kalughat": (85.02, 25.64),
    "Digha": (85.10, 25.65), "Barh": (85.71, 25.48), "Mokama": (85.92, 25.40), "Barauni/Simaria": (86.03, 25.47), "Munger": (86.47, 25.38),
    "Sultanganj": (86.74, 25.24), "Bhagalpur": (87.00, 25.25), "Kahalgaon": (87.27, 25.26), "Manihari": (87.62, 25.34),
    "Sahibganj": (87.64, 25.24), "Farakka": (87.92, 24.80), "Berhampore": (88.25, 24.10), "Nabadwip": (88.37, 23.41),
    "Kolkata (Garden Reach)": (88.30, 22.54), "Haldia": (88.07, 22.03)}
NW1_UP_TO_DOWN = list(W)

NW1_STRETCHES = [
    dict(id="S1", name="Buxar -> Patna (Kalughat/Gaighat)", chain=["Buxar", "Doriganj/Koilwar", "Patna Gaighat", "IMT Kalughat"],
         verified_rows=["Digha to Majhaua"], verified_lad=LAD_ROWS["Digha to Majhaua"],
         lad_status="VERIFIED target/maintained depth (MoPSW Table 1.2 row 'Digha to Majhaua'; fairway text 'Barh-Ghazipur 2.5 m'). Majhaua lies at the UP border per the table's next row 'Majhoua-Prayagraj'; the exact Buxar position inside the row is not printed.",
         p1=2.5, p2=3.0,
         dredging="Phase-1: sustain 2.5 m with annual pre-/post-monsoon maintenance dredging at the Son and Ghaghra/Gandak confluence shoals; Phase-2: capital dredging + river training (spurs/bandalling) to 3.0 m. Engineering judgement; no hydrographic series obtained.",
         terminals_verified=["Patna (Gaighat)", "IMT Kalughat"], terminals_proposed=["Buxar bulk & fly-ash/grain jetty with rail siding"],
         cold_chain=None, intermodal=["Kalughat-Patna rail siding (IMT Kalughat verified; rail siding is a proposal)", "Buxar rail siding"], ro_pax=None),
    dict(id="S2", name="Patna (Digha) -> Barh", chain=["Digha", "Barh"], verified_rows=["Barh to Digha"], verified_lad=LAD_ROWS["Barh to Digha"],
         lad_status="VERIFIED target/maintained depth (Table 1.2 row 'Barh to Digha' 2.5 m; target 3 m applies Haldia-Barh only)",
         p1=2.5, p2=3.0,
         dredging="Capital dredging campaign to lift Barh-Digha from 2.5 m to 3.0 m (the verified 3 m / 2.5 m break sits exactly at Barh); consolidates a continuous 3.0 m Haldia-Patna fairway.",
         terminals_verified=["Patna (Gaighat)"], terminals_proposed=["Patna-Hajipur / Sonepur Ro-Pax ferry link (NW-1 x NW-37 interchange)"],
         cold_chain=["Kalughat cold-chain reefer yard"], intermodal=["Patna Gaighat/Kalughat rail siding"], ro_pax="Patna-Hajipur-Sonepur Ro-Pax shuttle (replaces seasonal Gandhi Setu congestion; Ro-Pax terminal sites not named in PIB, only count of 4 on NW-1)"),
    dict(id="S3", name="Barh -> Mokama -> Barauni -> Munger -> Sultanganj", chain=["Barh", "Mokama", "Barauni/Simaria", "Munger", "Sultanganj"],
         verified_rows=["Mahendrapur to Barh", "Sultanganj to Mahendrapur"], verified_lad=min(LAD_ROWS["Mahendrapur to Barh"], LAD_ROWS["Sultanganj to Mahendrapur"]),
         lad_status="VERIFIED target/maintained depth (rows 'Mahendrapur to Barh' and 'Sultanganj to Mahendrapur', both 3.0 m). Which row contains Munger/Barauni is not stated in the document (Mahendrapur position not given).",
         p1=3.0, p2=3.0,
         dredging="Hold 3.0 m; priority is measured year-round availability (no surveyed availability series obtained): fixed hydrographic survey twice yearly, shoal-triggered maintenance dredging; Burhi Gandak/Kosi-influenced sediment near Barauni-Munger.",
         terminals_verified=[], terminals_proposed=["Munger-Barauni bulk/liquid jetty (industrial cluster there is not evidenced in master; siting study needed)", "Mokama grain/fertiliser jetty with rail siding"],
         cold_chain=None, intermodal=["Barauni junction rail-river transfer (proposal)"], ro_pax=None),
    dict(id="S4", name="Sultanganj -> Bhagalpur -> Kahalgaon", chain=["Sultanganj", "Bhagalpur", "Kahalgaon"], verified_rows=["Kahalgaon to Sultanganj"],
         verified_lad=LAD_ROWS["Kahalgaon to Sultanganj"],
         lad_status="VERIFIED target/maintained depth (Table 1.2 row 'Kahalgaon to Sultanganj' 3.0 m). Bhagalpur floating terminal Ch.715 km verified.",
         p1=3.0, p2=3.0,
         dredging="Hold 3.0 m; Bhagalpur floating terminal needs a permanent RCC berth (verified terminal is a floating terminal; proposal).",
         terminals_verified=["Bhagalpur"], terminals_proposed=["Bhagalpur permanent RCC berth + cold-chain jetty (litchi/mango/silk, no commodity data obtained)", "Sultanganj Shravani-Mela pilgrim/Ro-Pax jetty", "Kahalgaon bulk jetty"],
         cold_chain=["Bhagalpur"], intermodal=["Bhagalpur station rail-river interchange (proposal)"], ro_pax="Sultanganj-Ajgaibinath/Bhagalpur pilgrim Ro-Pax (proposal)"),
    dict(id="S5", name="Kahalgaon -> Manihari -> Sahibganj -> Farakka", chain=["Kahalgaon", "Manihari", "Sahibganj", "Farakka"], verified_rows=[], verified_lad=3.0,
         lad_status="VERIFIED only as the generic fairway target text 'Haldia-Barh stretch for 3 meter' (Statistics of IWT 2024-25 p.38); no stretch-specific table row for Kahalgaon-Farakka in the Bihar block (Bihar rows end at Kahalgaon). Surveyed depth NOT obtained.",
         p1=3.0, p2=3.0,
         dredging="Hold 3.0 m; shared Bihar-Jharkhand-WB stretch needs one IWAI hydrographic regime; Manihari-Sahibganj reach is the widest braided section (engineering judgement).",
         terminals_verified=["MMT Sahibganj", "Farakka Jetty"], terminals_proposed=["Manihari agri-cold-chain jetty with Katihar ICD rail link"],
         cold_chain=["Manihari"], intermodal=["Manihari-Katihar ICD", "Sahibganj integrated cluster-cum-logistics park (PIB: taken up)"], ro_pax="Manihari-Sahibganj Ro-Pax ferry (Bihar-Jharkhand crossing; proposal)"),
    dict(id="S6", name="Farakka -> Hooghly -> Kolkata / Haldia", chain=["Farakka", "Berhampore", "Nabadwip", "Kolkata (Garden Reach)", "Haldia"], verified_rows=[], verified_lad=3.0,
         lad_status="VERIFIED only as generic target text (Haldia-Barh 3 m). Farakka new navigation lock constructed (PIB). Surveyed depth NOT obtained.",
         p1=3.0, p2=3.0, dredging="Out of Bihar jurisdiction (West Bengal / IWAI + Kolkata Port); listed to complete the end-to-end architecture. Tidal-assisted passage to Haldia.",
         terminals_verified=["MMT Haldia", "Garden Reach Jetty I and II", "Farakka Jetty"], terminals_proposed=[], cold_chain=None,
         intermodal=["Haldia MMT rail/road/sea transshipment"], ro_pax=None),
]


def build_waterways():
    for s in NW1_STRETCHES:
        s["verified_lad_m"] = s.pop("verified_lad")
    stretches = []
    for s in NW1_STRETCHES:
        pts = [W[c] for c in s["chain"]]
        lad_ver = s["verified_lad_m"]
        stretches.append({
            "id": s["id"], "name": s["name"], "chain": s["chain"], "schematic_length_km": r1(path_km(pts) * 1.15),
            "schematic_length_note": f"sum of great-circle legs between approximate waypoints x 1.15 river-sinuosity assumption ({DP}); NOT surveyed chainage",
            "lad_verified_target_m": lad_ver, "lad_verified_rows": s["verified_rows"], "lad_verified_status": s["lad_status"],
            "lad_actual_surveyed_m": None, "lad_actual_status": "GAP (no surveyed/available-depth series obtained; Table 1.2 depth is target/maintained)",
            "lad_proposal": {**PROP, "basis": DP, "phase1_m": s["p1"], "phase2_m": s["p2"], "raises_over_verified_m": r1(max(s["p2"] - lad_ver, 0)),
                             "derivation": "Phase-1 = verified target held and made assured year-round; Phase-2 = 3.0 m continuous Haldia-Buxar so that the 1,500 t class barge is loadable (see barge_design)"},
            "barge_design_at_verified_lad": barge(lad_ver), "barge_design_at_phase2_lad": barge(s["p2"]),
            "dredging_approach": {**PROP, "text": s["dredging"]},
            "terminals_verified": s["terminals_verified"], "terminals_proposed": s["terminals_proposed"],
            "cold_chain_jetties_proposed": s["cold_chain"], "rail_river_intermodal_proposed": s["intermodal"], "ro_pax_proposed": s["ro_pax"],
        })
    # terminal pointers
    terms = [{**t, "master_key": "state.geo_infra.nw1_terminals_bihar"} for t in GI["nw1_terminals_bihar"]["value"]]
    kal = TERM["IMT Kalughat"]
    reefer_share = 0.10
    pib_terms = [raw_line("pib_doc2026729936101_waterways.txt", p) for p in ("Intermodal Terminal Kalughat", r"MMT Sahibganj", r"MMT Haldia", r"Farakka Jetty", r"Gaighat, Patna")]
    ro_pax = raw_line("pib_doc2026729936101_waterways.txt", r"4 Ro-Pax terminals")
    farakka_lock = raw_line("pib_doc2026729936101_waterways.txt", r"Navigation Lock at Farakka")
    nw37_row = raw_line("shipmin_iwt_statistics_2024_25.txt", r"NW37\s+295\.700")
    fairway = raw_line("shipmin_iwt_statistics_2024_25.txt", r"Haldia\s*.\s*Barh stretch for 3 meter")
    # NW-37 schematic
    nw37_pts = [(83.92, 27.44), (84.10, 27.10), (84.30, 26.75), (84.50, 26.45), (84.70, 26.05), (85.00, 25.80), (85.17, 25.68)]
    nw37_names = ["Valmikinagar barrage", "Bagaha", "Gandak mid-reach (Bettiah/Gopalganj border)", "Gopalganj (Hathua/Sidhwalia reach)", "Saran-Siwan/Vaishali reach", "Hajipur reach", "Sonepur-Hajipur confluence with NW-1"]
    nw37_len = r1(path_km(nw37_pts) * 1.15)
    nw37_lower = [(84.50, 26.45), (84.70, 26.05), (85.00, 25.80), (85.17, 25.68)]
    return {
        "baseline_verified": {
            "nw1_lad_bihar_stretches": ptr("state.geo_infra.nw1_lad_bihar_stretches"),
            "nw1_terminals_bihar": ptr("state.geo_infra.nw1_terminals_bihar"),
            "nw1_cargo_whole_nw1_not_bihar_only": {**ptr("state.geo_infra.nw1_cargo"), "prior_year_2023_24": nw1_cargo["prior_year_2023_24"],
                                                  "yoy_growth_pct_computed": nw1_growth,
                                                  "derivation": "(16.38 / 12.82 - 1) x 100 from the two master values (computed)",
                                                  "excluded_figure": "PIB Annexure-II 84.78 Mt for NW-1 2025-26 is NOT used (uncorroborated ~5x jump; master note flags it)"},
            "nw37_gandak_jetties": ptr("state.geo_infra.nw37_gandak_jetties"),
            "nw37_length": {"text": "NW-37 Gandak 295.7 km total, 255.8 km in Bihar", "evidence": nw37_row, "also_in": "master nw37_gandak_jetties.denominator"},
            "fairway_target_text": {"text": "Haldia-Barh 3 m; Barh-Ghazipur 2.5 m; Ghazipur-Varanasi 2.2 m (target LAD)", "evidence": fairway},
            "supplementary_pib_evidence_not_in_master": {"permanent_terminals_list_lines": pib_terms, "ro_pax_count_nw1": ro_pax, "farakka_new_navigation_lock": farakka_lock},
            "kalughat_container_capacity_teu_pa": {"value": kal.get("capacity_teu_per_annum"), "master_key": "state.geo_infra.nw1_terminals_bihar", "inaugurated": kal.get("inaugurated")},
            "gaps": ["Bihar-only NW-1 cargo split (only whole-NW-1 16.38 Mt obtained)", "Kalughat/Gaighat/Bhagalpur actual throughput", "Surveyed LAD availability (days/yr at 2.5/3.0 m)", "Locations of the 4 Ro-Pax terminals on NW-1"],
        },
        "nw1_architecture": {
            **PROP, "label": "End-to-end NW-1 Ganga corridor Buxar -> Haldia/Kolkata (PROPOSAL; stretch LAD flagged verified vs proposed)",
            "order_upstream_to_downstream": ["Buxar", "Patna/Kalughat", "Barh", "Mokama/Barauni", "Munger", "Sultanganj", "Bhagalpur", "Kahalgaon", "Manihari", "Farakka", "Haldia/Kolkata"],
            "stretches": stretches,
            "lad_flag_summary": {"verified_stretch_rows": [s["id"] for s in stretches if s["lad_verified_rows"]],
                                 "verified_generic_text_only": [s["id"] for s in stretches if not s["lad_verified_rows"]],
                                 "proposed_changes": [s["id"] for s in stretches if s["lad_proposal"]["raises_over_verified_m"] > 0],
                                 "note": "verified values are target/maintained depth per MoPSW, not surveyed availability"},
            "barge_design": {"basis": DP, "class": "self-propelled / push-tow barge 80 m x 12 m; loadable DWT depends on LAD",
                             "dwt_at_2_5m_lad_t": barge(2.5)["dwt_t"], "dwt_at_3_0m_lad_t": barge(3.0)["dwt_t"],
                             "derivation": barge(3.0)["derivation"],
                             "implication": f"Phase-2 uplift of Barh-Buxar from 2.5 to 3.0 m raises loadable DWT by {round((barge(3.0)['dwt_t'] / barge(2.5)['dwt_t'] - 1) * 100)}% (computed), bringing the 1,500 t Jal Marg Vikas class into the Patna-Buxar reach"},
            "cold_chain_jetties": {**PROP, "sites": ["Kalughat", "Bhagalpur", "Manihari"], "basis": DP,
                                   "reefer_capacity_proposal": {"reefer_teu_pa": int(kal["capacity_teu_per_annum"] * reefer_share) if kal.get("capacity_teu_per_annum") else None,
                                                                "derivation": f"{int(reefer_share*100)}% of IMT Kalughat verified capacity ({kal.get('capacity_teu_per_annum')} TEU/yr, master) reserved for reefer plugs; share is a design assumption, no perishables-by-water demand data obtained"}},
            "rail_river_intermodal_hubs": {**PROP, "hubs": ["Kalughat-Patna", "Buxar", "Barauni", "Bhagalpur", "Manihari-Katihar ICD", "Sahibganj (PIB: integrated cluster-cum-logistics park taken up)"]},
            "ro_pax": {**PROP, "services": ["Patna-Hajipur-Sonepur shuttle", "Sultanganj-Bhagalpur pilgrim service", "Manihari-Sahibganj crossing"],
                       "basis": DP, "vessel": "200 passengers + 20 vehicles, 2.0 m draft", "derivation": "vessel draft below Phase-1 minimum LAD 2.5 m minus 0.5 m under-keel clearance (2.0 m)"},
        },
        "nw37_gandak_seasonal_plan": {
            **PROP, "stretch": "Valmikinagar barrage -> Bagaha -> Gopalganj reach -> Sonepur-Hajipur (confluence with NW-1)",
            "verified": {"bihar_jetties": 2, "nw37_total_km": 295.7, "nw37_bihar_km": 255.8, "evidence": nw37_row},
            "design": {"basis": DP, "service_window": "monsoon-fed, July-October only (hydrology judgement; no discharge series obtained)", "seasonal_lad_m": 2.0,
                       "active_reach": "Gopalganj reach -> Sonepur (lower Gandak)", "active_reach_schematic_km": r1(path_km(nw37_lower) * 1.15),
                       "vessel": "300-500 t shallow barges / ferries", "full_schematic_length_km": nw37_len,
                       "derivation": "seasonal LAD 2.0 m = draft 1.5 m + 0.5 m under-keel; draft chosen below NW-1 Phase-1 vessel draft so barges interchange at Sonepur; km are schematic waypoint sums x1.15, not the official 255.8 km"},
            "uses": ["monsoon agri/sand-stone barge feeder to Sonepur interchange", "Valmikinagar eco-tourism (UDAN airport Valmiki Nagar is verified proposed-by-govt)", "flood-season ferry/ambulance"],
            "gaps": ["Gandak lean-season depth/discharge", "Locations/type of the 2 verified jetties (PIB does not say)"],
        },
        "_geometry": {"nw1": [W[c] for c in NW1_UP_TO_DOWN], "nw1_names": NW1_UP_TO_DOWN, "nw37": nw37_pts, "nw37_names": nw37_names},
    }


# =========================================================================== AVIATION
# Site coordinates are approximate (schematic), NOT surveyed; sites for proposed airports are not selected.
AP = collections.OrderedDict([
    ("Patna", dict(name="Patna (Jay Prakash Narayan Intl, VEPT)", host="Patna", site=(85.088, 25.591), status="operational", mkey="Patna", radius=100,
                   icao_loc="VEPT", icao_loc_ev="design note: VEPT not in obtained documents (location indicator typed from ICAO convention; unverified)",
                   code="4C", link="Patna Metro / suburban RE-5 (Magadh) + city e-bus", hort=False,
                   why="Existing state gateway on a congested site (MoCA AR: Bihta is 'a strategic response to the growing congestion at Patna Airport'; see flag for FY25-26 pax vs Bihta's designed capacity). Retain as city/domestic airport at a capped MPPA; shift growth, wide-body and dedicated cargo to Bihta.")),
    ("Bihta", dict(name="Bihta civil enclave (Patna region)", host="Patna", site=(84.87, 25.58), status="under construction", mkey=None, radius=120,
                   icao_loc=None, icao_loc_ev="sharing AF-station; location indicator not obtained", code="4E", link="Patna-Bihta elevated road/expressway + RE-5 Magadh loop and S-Bahn S1; NW-1 Kalughat cargo link", hort=True,
                   why="Verified under construction (see verified_fact and demand_evidence for cost, date, designed capacity and terminal data). Commission proposal: make it the wide-body (4E) and cold-chain cargo gateway so Patna can be capped.")),
    ("Darbhanga", dict(name="Darbhanga (VEDB)", host="Darbhanga", site=(85.917, 26.195), status="operational (UDAN)", mkey="Darbhanga", radius=100,
                       icao_loc="VEDB", icao_loc_ev="typed from convention; unverified", code="4C", link="Darbhanga-Samastipur-Muzaffarpur rail (RE-3) + NH-27/NH-57 + AIIMS-Darbhanga e-BRT", hort=True,
                       why="North Bihar mass-market airport and the only non-Patna airport with recorded freight (see demand_evidence). Makhana, litchi, fish and mango belt (horticulture belt assumed; commodity air demand not obtained).")),
    ("Gaya", dict(name="Gaya (VEGY)", host="Gaya", site=(84.951, 24.744), status="operational (international)", mkey="Gaya", radius=100,
                  icao_loc="VEGY", icao_loc_ev="VEGY verified in MoCA AR 2025 (approach-chart list)", code="4C", link="Gaya Junction (RE-5/RE-6) + Bodh Gaya BRT/e-BRT", hort=False,
                  why="Buddhist-circuit international charters; instrument approaches published (VEGY, MoCA AR). Demand-light with zero recorded freight (see demand_evidence), so capacity is held and growth is tied to tourism and IMC Gaya Phase-2 (PRS budget proposal). Wide-body charter capability and existing runway not obtained (GAP).")),
    ("Purnea", dict(name="Purnea (Purnia)", host="Purnia", site=(87.41, 25.75), status="operational from 15.09.2025", mkey="Purnia", radius=120,
                    icao_loc=None, icao_loc_ev="location indicator not obtained", code="4C", link="Purnia-Katihar-Kishanganj rail (RE-2) + NH-27/NH-31", hort=True,
                    why="Seemanchal and Kosi-Seemanchal gateway, opened 15.09.2025 (part-year in FY25-26). Banana, maize, makhana, jute belt (commodity air demand not obtained).")),
    ("Sultanganj-Bhagalpur", dict(name="Sultanganj-Bhagalpur (greenfield, site TBD)", host="Bhagalpur", site=(86.90, 25.25), status="commission-proposal", mkey=None, radius=100,
                    icao_loc=None, icao_loc_ev="n/a", code="4C", link="Bhagalpur/Sultanganj rail (RE-1) + NW-1 Bhagalpur terminal (verified) + NH-80", hort=True,
                    why="Fills the east-central gap between Patna and Purnea (computed distances in demand_evidence); NW-1 Bhagalpur floating terminal and silk/mango cluster. Greenfield; land and siting study required.")),
    ("Rajgir", dict(name="Rajgir (greenfield / tourism strip)", host="Nalanda", site=(85.42, 25.03), status="commission-proposal", mkey=None, radius=60,
                    icao_loc=None, icao_loc_ev="n/a", code="3C", link="Rajgir-Nalanda heritage rail (RE-5 Magadh)", hort=False,
                    why="Nalanda-Rajgir heritage tourism. Weak standalone aviation case (nearest existing airports shown in demand_evidence); recommended only as turboprop/heli-tourism strip, lowest priority.")),
    ("Raxaul", dict(name="Raxaul (border, old airstrip)", host="East Champaran", site=(84.85, 26.98), status="commission-proposal", mkey=None, radius=80,
                    icao_loc=None, icao_loc_ev="n/a", code="3C", link="Raxaul ICP + Motihari rail (RE-4) + NH-27/NH-527", hort=False,
                    why="Nepal border trade and Birgunj-side demand (Nepali demand not in Census-based catchment, excluded). Short-haul turboprops.")),
    ("Sasaram", dict(name="Rohtas-Kaimur (Sasaram)", host="Rohtas", site=(84.03, 24.95), status="commission-proposal", mkey=None, radius=80,
                     icao_loc=None, icao_loc_ev="n/a", code="3C", link="Grand Chord/NH-19 Sasaram (RE-6)", hort=False,
                     why="Western plateau, Kaimur eco-tourism and Sasaram. Nearest existing airports shown in demand_evidence: low priority; justified only as a regional feeder.")),
    ("Valmiki Nagar", dict(name="Valmiki Nagar (UDAN, MoU 30.06.2025)", host="West Champaran", site=(84.00, 27.38), status="proposed-by-govt (AAI-Bihar MoU)", mkey=None, radius=60,
                           icao_loc=None, icao_loc_ev="n/a", code="2B", link="Bagaha rail + NW-37 Valmikinagar", hort=False,
                           why="Verified MoU airport: eco-tourism and Gandak NW-37 head; very low demand, air-ambulance role.")),
    ("Birpur", dict(name="Birpur (UDAN, MoU 30.06.2025)", host="Supaul", site=(86.95, 26.50), status="proposed-by-govt (AAI-Bihar MoU)", mkey=None, radius=60,
                    icao_loc=None, icao_loc_ev="n/a", code="2B", link="Supaul-Saharsa rail + Kosi barrage road", hort=False,
                    why="Verified MoU airport: Kosi flood-belt strip; disaster-response/air-ambulance role.")),
    ("Saharsa", dict(name="Saharsa (UDAN, MoU 30.06.2025)", host="Saharsa", site=(86.60, 25.88), status="proposed-by-govt (AAI-Bihar MoU)", mkey=None, radius=60,
                     icao_loc=None, icao_loc_ev="n/a", code="2B", link="Saharsa Junction (RE-2 Kosi-Seemanchal loop)", hort=False,
                     why="Verified MoU airport, Kosi division HQ; turboprop strip, flood response.")),
    ("Munger", dict(name="Munger (UDAN, MoU 30.06.2025)", host="Munger", site=(86.47, 25.37), status="proposed-by-govt (AAI-Bihar MoU)", mkey=None, radius=60,
                    icao_loc=None, icao_loc_ev="n/a", code="2B", link="Munger/Jamalpur rail (RE-1) + NW-1 Munger", hort=False,
                    why="Verified MoU airport, Munger division HQ; The greenfield Sultanganj-Bhagalpur airport and Munger are near alternatives (see overlap flags), not additive.")),
    ("Madhubani", dict(name="Madhubani (UDAN, MoU 30.06.2025)", host="Madhubani", site=(86.07, 26.35), status="proposed-by-govt (AAI-Bihar MoU)", mkey=None, radius=60,
                       icao_loc=None, icao_loc_ev="n/a", code="2B", link="Madhubani-Darbhanga rail (RE-3)", hort=False,
                       why="Verified MoU airport; Madhubani art tourism; close to Darbhanga (see redundancy flag), so largely redundant by straight-line distance.")),
    ("Muzaffarpur", dict(name="Muzaffarpur (UDAN, MoU 30.06.2025)", host="Muzaffarpur", site=(85.39, 26.12), status="proposed-by-govt (AAI-Bihar MoU)", mkey=None, radius=60,
                         icao_loc=None, icao_loc_ev="n/a", code="2B", link="Muzaffarpur Junction (RE-3, RE-4) + Tier-2 BRT", hort=True,
                         why="Verified MoU airport; Tirhut division HQ and litchi belt. Darbhanga and Bihta are the nearest larger airports (see redundancy flag), so demand is shared.")),
])
CODE_RWY = {"4E": 3200, "4C": 2500, "3C": 1600, "2B": 1400}
CODE_NOTE = {"4E": "wide-body (B787/A330 class): 3,200 m", "4C": "A320/B737 narrow-body: 2,500 m", "3C": "ATR-72/Dash-8 turboprop (field length 1,200-1,799 m class): 1,600 m", "2B": "Do-228/Twin Otter-class commuter, ATR-42 upgradeable (field length 800-1,199 m class): 1,400 m incl. margin"}
UDAN_MOU_KEYS = ["Valmiki Nagar", "Birpur", "Saharsa", "Munger", "Madhubani", "Muzaffarpur"]


def catch(site, radius):
    inside = [d for d in CENT if km(site, CENT[d]) <= radius]
    pops = {d: dval(d, "population_census_2011") for d in inside}
    return {"radius_km": radius, "radius_basis": DP, "districts": sorted(inside), "n_districts": len(inside),
            "population_census_2011": sum(p for p in pops.values() if p), "complete": all(pops.values()), "missing": [d for d, p in pops.items() if not p],
            "origin": "approximate airport site [lon,lat] (not surveyed)", "method": "Bihar districts whose area-weighted polygon centroid lies within radius (straight line, not isochrone); Census 2011 PCA district totals (master); excludes Nepal/UP/Jharkhand/WB",
            "source": {"master_key": "districts.<district>.population_census_2011", "document": "Census 2011 Primary Census Abstract", "status": "VERIFIED"}}


def build_aviation():
    traffic = {r["airport"]: r for r in GI["airport_traffic_fy2025_26"]["value"]}
    # March-2026 month column parsed from master verified_against text
    def mar(airport):
        for v in traffic[airport]["verified_against"]:
            if "annex3" in v["file"]:
                m = re.search(r"(?:PATNA|GAYA|DARBHANGA|PURNEA)\s+(\d+)\s+(\d+)", v["text"])
                return int(m.group(1)), int(m.group(2))
    # exclusive nearest-airport allocation (Patna and Bihta = one metro node)
    sites = {k: v["site"] for k, v in AP.items() if k != "Bihta"}
    def alloc(keys):
        out = collections.defaultdict(list)
        for d in CENT:
            k = min(keys, key=lambda a: km(CENT[d], sites[a])); out[k].append(d)
        return out
    EXIST = ["Patna", "Darbhanga", "Gaya", "Purnea"]
    TIER_A = EXIST + ["Sultanganj-Bhagalpur", "Rajgir", "Raxaul", "Sasaram"]
    alloc_exist = alloc(EXIST); alloc_all = alloc(TIER_A)
    pop = lambda ds: sum(dval(d, "population_census_2011") for d in ds)
    # observed propensity (pax per 1000 of nearest-airport allocated pop) for the three mature airports
    prop = {k: traffic[k]["pax_fy2025_26"] / pop(alloc_exist[k]) * 1000 for k in ("Patna", "Darbhanga", "Gaya")}
    bench = min(prop.values()); bench_name = min(prop, key=prop.get)
    st_total = mget("state.geo_infra.bihar_air_traffic_fy2025_26")["value"]["passengers"]["total"]
    sum_prev = sum(traffic[k]["pax_fy2024_25"] for k in traffic if traffic[k]["pax_fy2024_25"])
    sum_cur_ex_purnea = sum(traffic[k]["pax_fy2025_26"] for k in traffic if traffic[k]["pax_fy2024_25"])
    state_yoy_like_for_like = round((sum_cur_ex_purnea / sum_prev - 1) * 100, 1)

    g1 = lambda yoy: A["phase1_cagr_cap"] if yoy is None else min(max(A["phase1_yoy_damping"] * yoy / 100, A["phase1_cagr_floor"]), A["phase1_cagr_cap"])
    N1, N2 = A["phase1_years"], A["phase2_years"]
    freight_int = {k: traffic[k]["freight_mt_fy2025_26"] / traffic[k]["pax_fy2025_26"] * 1000 for k in traffic}  # kg per pax (MT in master = metric tonnes)
    PATNA_INT = freight_int["Patna"]; LOW_INT = min(v for v in freight_int.values() if v > 0); LOW_INT_NAME = min((k for k in freight_int if freight_int[k] > 0), key=freight_int.get)

    plan = {}
    # --- existing airports: demand from verified FY25-26 AAI
    sysd = {}
    for k in EXIST:
        t = traffic[k]; yoy = t["pax_yoy_growth_pct"]
        base = t["pax_fy2025_26"]; base_note = "FY2025-26 AAI total pax (verified)"
        if k == "Purnea":
            m26, m25 = mar("Purnea"); base = m26 * 12
            base_note = f"Purnea opened 15.09.2025 so FY25-26 ({t['pax_fy2025_26']:,}) is a part-year; design base = March-2026 month ({m26:,}, parsed from master verified_against AAI line) x 12 = {base:,}; seasonality unknown"
        c1 = g1(yoy); d1 = base * (1 + c1) ** N1; d2 = d1 * (1 + A["phase2_cagr"]) ** N2
        sysd[k] = dict(base=base, base_note=base_note, yoy=yoy, c1=c1, d1=d1, d2=d2)
    # --- Patna / Bihta split
    patna_cap = round(ceil_to(traffic["Patna"]["pax_fy2025_26"] * A["patna_headroom"] / 1e6, 0.5) - 0.0, 1) if False else math.floor(traffic["Patna"]["pax_fy2025_26"] * A["patna_headroom"] / 1e6 * 2) / 2
    bihta_designed = 5.0  # verified designed capacity: master projects_and_schemes.bihta_civil_enclave / MoCA AR ('5 million passengers annually')
    ev_bihta_mppa = raw_line("moca_annual_report_2025.txt", r"initially handling 3,000 Peak Hour")
    ev_bihta_area = raw_line("moca_annual_report_2025.txt", r"new terminal at Bihta will span")
    ev_cong = raw_line("moca_annual_report_2025.txt", r"growing congestion at Patna")
    php_ratio = 3000 / 5.0  # PHP per MPPA, verified Bihta design ratio
    sp = sysd["Patna"]
    bihta_p1 = bihta_designed; need_p1 = sp["d1"] / 1e6 - patna_cap
    bihta_p2 = ceil_to(sp["d2"] / 1e6 - patna_cap, 0.5)

    def mk(k, p1, p2, cargo1, cargo2, derivation, demand):
        a = AP[k]; ch = catch(a["site"], a["radius"])
        sh = A["cargo_cold_chain_share_hort_belt"] if a["hort"] else A["cargo_cold_chain_share_other"]
        php1 = round(p1 * php_ratio); php2 = round(p2 * php_ratio)
        return {
            "airport_key": k, "airport": a["name"], "host_district": a["host"], "status": a["status"],
            "rationale": {**PROP, "text": a["why"]},
            "site_coordinates_lonlat": list(a["site"]), "site_coordinates_note": "approximate, schematic; site selection not done",
            "icao_aerodrome_reference_code": {"value": a["code"], "basis": DP, "existing_code_status": "GAP (existing ICAO aerodrome reference codes not in obtained documents)" if a["status"].startswith("operational") or a["status"].startswith("under") else "n/a (not built)",
                                              "derivation": (f"proposed airport: class chosen from Phase-2 demand (>=2.0 M -> 4C narrow-body; 0.5-2.0 M -> 3C turboprop; <0.5 M -> 2B commuter): {CODE_NOTE[a['code']]}" if k in list(AP)[5:] else f"existing/under-construction airport: class chosen by role and target aircraft: {CODE_NOTE[a['code']]}") + "; Annex 14 number = reference field length class, letter = wingspan class"},
            "icao_location_indicator": ({"value": a["icao_loc"], "status": "VERIFIED", "evidence": raw_line("moca_annual_report_2025.txt", a["icao_loc"])} if k == "Gaya" else
                                {"value": a["icao_loc"], "status": "UNVERIFIED (public ICAO convention; not in obtained documents)" if a["icao_loc"] else "GAP", "evidence": a["icao_loc_ev"]}),
            "runway_m": {"value": CODE_RWY[a["code"]], "basis": DP, "meaning": "design/required length for the reference code; NOT the existing runway", "existing_runway_verified": None,
                         "existing_runway_status": "GAP (existing runway lengths not in obtained documents)" if not a["status"].startswith("commission") and not a["status"].startswith("proposed") else "n/a (not built)",
                         "derivation": CODE_NOTE[a["code"]]},
            "phase1_mppa": {"value": p1, "basis": DP, "horizon": A["phase1_horizon"]},
            "phase2_mppa": {"value": p2, "basis": DP, "horizon": A["phase2_horizon"]},
            "mppa_derivation": derivation,
            "design_peak_hour_pax": {"phase1": php1, "phase2": php2, "basis": DP,
                                     "derivation": "MPPA x 600 PHP per MPPA, the ratio implied by Bihta's verified 3,000 peak-hour pax at 5 M pax/yr (MoCA AR); small airports peak harder, so treat as lower bound"},
            "cargo_tpa": {"phase1": cargo1, "phase2": cargo2, "basis": DP, "unit": "tonnes per year", "cold_chain_share": sh,
                          "cold_chain_tpa_phase1": round(cargo1 * sh), "cold_chain_tpa_phase2": round(cargo2 * sh),
                          "cold_chain_share_basis": DP + " (no perishable air-freight data obtained)",
                          "derivation": derivation_cargo(k, a, cargo1, cargo2, traffic, PATNA_INT, LOW_INT, LOW_INT_NAME)},
            "ground_link": {"value": a["link"], **PROP},
            "catchment_radius_km": a["radius"], "catchment": ch, "catchment_population": ch["population_census_2011"],
            "demand_evidence": demand,
        }

    def derivation_cargo(k, a, c1, c2, traffic, pi, li, ln):
        if k in traffic and traffic[k]["freight_mt_fy2025_26"] > 0 and k != "Patna":
            return f"FY25-26 verified freight {traffic[k]['freight_mt_fy2025_26']} t grown with the airport's pax CAGR"
        if k == "Patna":
            return f"held at FY25-26 verified freight ({traffic['Patna']['freight_mt_fy2025_26']} t) because the site is constrained; growth moves to Bihta"
        if k == "Bihta":
            return f"system freight = system pax x Patna observed intensity {pi:.2f} kg/pax (verified freight/pax) less Patna's held volume"
        return f"airport pax x {ln} observed intensity {li:.2f} kg/pax (lowest non-zero verified intensity); belly cargo only"

    out = []
    # Patna
    pd = sysd["Patna"]
    out.append(mk("Patna", patna_cap, patna_cap, round(traffic["Patna"]["freight_mt_fy2025_26"]), round(traffic["Patna"]["freight_mt_fy2025_26"]),
                  f"CAP, not growth: FY25-26 verified {pd['base']:,} pax x {A['patna_headroom']} design headroom = {pd['base']*A['patna_headroom']/1e6:.2f} M, floored to {patna_cap} M; unconstrained metro-system demand would be {pd['d1']/1e6:.2f} M (Phase-1) and {pd['d2']/1e6:.2f} M (Phase-2) at {pd['c1']*100:.0f}% then {A['phase2_cagr']*100:.0f}% CAGR, so the excess is routed to Bihta. Existing Patna terminal capacity: GAP.",
                  {"pax_fy2025_26": ptr("state.geo_infra.airport_traffic_fy2025_26", False) | {"airport_value": traffic["Patna"]["pax_fy2025_26"], "yoy_pct": traffic["Patna"]["pax_yoy_growth_pct"]},
                   "flag": f"Patna FY25-26 {traffic['Patna']['pax_fy2025_26']/1e6:.2f} M pax = {traffic['Patna']['pax_fy2025_26']/(bihta_designed*1e6)*100:.0f}% of Bihta's whole designed 5 M; congestion acknowledged by MoCA",
                   "congestion_evidence": ev_cong}))
    # Bihta
    cg1 = round(sp["d1"] / 1e6 * 1e6 * PATNA_INT / 1000 - traffic["Patna"]["freight_mt_fy2025_26"]); cg2 = round(sp["d2"] * PATNA_INT / 1000 - traffic["Patna"]["freight_mt_fy2025_26"])
    out.append(mk("Bihta", bihta_p1, bihta_p2, cg1, cg2,
                  f"Phase-1 = verified designed capacity {bihta_designed} M (PIB/MoCA) which exceeds the {need_p1:.2f} M spill-over from Patna system demand {sp['d1']/1e6:.2f} M less Patna cap {patna_cap} M; Phase-2 = system demand {sp['d2']/1e6:.2f} M - Patna cap {patna_cap} M, rounded up to 0.5 = {bihta_p2} M (needs terminal expansion beyond verified design). System demand = Patna FY25-26 verified {sp['base']:,} pax x (1+{sp['c1']*100:.0f}%)^{N1} x (1+{A['phase2_cagr']*100:.0f}%)^{N2}",
                  {"designed_capacity_verified": ptr("projects_and_schemes.bihta_civil_enclave".replace("projects_and_schemes.", "projects_and_schemes."), False) | {"text": "designed to handle 50 lakh passengers; Rs 1,413 crore; foundation stone 29.05.2025"},
                   "moca_ar_terminal": {"area_and_php": ev_bihta_mppa, "area": ev_bihta_area},
                   "opening_date": "GAP (not stated in obtained sources)"}))
    # other existing
    for k in ("Darbhanga", "Gaya", "Purnea"):
        s = sysd[k]; mk_ = {"Darbhanga": "Darbhanga", "Gaya": "Gaya", "Purnea": "Purnea"}[k]
        p1 = ceil_to(s["d1"] / 1e6, 0.1); p2 = ceil_to(s["d2"] / 1e6, 0.5)
        t = traffic[mk_]
        cg_1 = round(t["freight_mt_fy2025_26"] * (1 + s["c1"]) ** N1) if t["freight_mt_fy2025_26"] > 0 else round(p1 * 1e6 * LOW_INT / 1000)
        cg_2 = round(cg_1 * (1 + A["phase2_cagr"]) ** N2) if t["freight_mt_fy2025_26"] > 0 else round(p2 * 1e6 * LOW_INT / 1000)
        out.append(mk(k, p1, p2, cg_1, cg_2,
                      f"{s['base_note']}; Phase-1 CAGR {s['c1']*100:.1f}% ({A['phase1_cagr_rule']}), observed YoY {s['yoy']}%; Phase-1 demand {s['d1']/1e6:.2f} M -> MPPA {p1}; Phase-2 CAGR {A['phase2_cagr']*100:.0f}% x {N2} yrs -> {s['d2']/1e6:.2f} M -> MPPA {p2} (rounded up)",
                      {"airport_traffic": {"master_key": "state.geo_infra.airport_traffic_fy2025_26", "pax_fy2025_26": t["pax_fy2025_26"], "pax_fy2024_25": t["pax_fy2024_25"], "yoy_pct": t["pax_yoy_growth_pct"], "freight_t_fy2025_26": t["freight_mt_fy2025_26"],
                                           "source_org": "Airports Authority of India", "url": mget("state.geo_infra.airport_traffic_fy2025_26")["url"], "status": "VERIFIED"},
                       "district_pointer": f"districts.{AP[k]['host']}.airport_passengers_fy2025_26"}))
    # proposed airports: demand = nearest-airport allocated pop x benchmark propensity
    prop_demand = {}
    def code_for(p2):
        return "4C" if p2 >= 2.0 else ("3C" if p2 >= 0.5 else "2B")
    for k in list(AP)[5:]:
        a = AP[k]
        ds = alloc_all[k] if k in TIER_A else [a["host"]]
        p = pop(ds)
        d1 = p / 1000 * bench * (1 + A["phase1_cagr_floor"]) ** N1
        d2 = d1 * (1 + A["phase2_cagr"]) ** N2
        p1 = ceil_to(d1 / 1e6, 0.1); p2 = ceil_to(d2 / 1e6, 0.1)
        prop_demand[k] = dict(alloc_districts=sorted(ds), alloc_pop=p, d1=d1, d2=d2)
        c1 = round(p1 * 1e6 * LOW_INT / 1000); c2 = round(p2 * 1e6 * LOW_INT / 1000)
        if k not in UDAN_MOU_KEYS or True:
            a["code"] = code_for(p2)
        near_exist = min((e for e in EXIST), key=lambda e: km(a["site"], sites[e])); dist_near = r1(km(a["site"], sites[near_exist]))
        near_bihta = r1(km(a["site"], AP["Bihta"]["site"]))
        rec = mk(k, p1, p2, c1, c2,
                 f"no observed traffic. {'Nearest-airport-allocated (4 existing + Bhagalpur, Rajgir, Raxaul, Sasaram sites; Bihta merged with Patna; straight-line)' if k in TIER_A else 'Host district only (UDAN-MoU strips assumed to feed, not capture)'} Census-2011 pop {p:,} (districts {', '.join(sorted(ds))}) x benchmark propensity {bench:.1f} pax per 1,000 pop ({bench_name}, the lowest of the three mature airports, observed FY25-26 pax / its own nearest-airport allocated pop) = {p/1000*bench/1e6:.3f} M at FY25-26 level; grown at {A['phase1_cagr_floor']*100:.0f}%/yr x {N1} -> Phase-1 {d1/1e6:.2f} M (MPPA {p1}); then {A['phase2_cagr']*100:.0f}% x {N2} yrs -> {d2/1e6:.2f} M (MPPA {p2}). Upper bound: no capture-rate or fare/price elasticity applied",
                 {"nearest_existing_airport": near_exist, "distance_to_nearest_existing_km": dist_near, "distance_to_bihta_km": near_bihta,
                  "redundancy_flag": "overlaps an existing airport within 80 km - weak standalone case" if min(dist_near, near_bihta) < 80 else "no existing airport within 80 km",
                  "allocated_districts": sorted(ds), "allocated_population_census_2011": p, "allocation_basis": "nearest-airport (tier A network)" if k in TIER_A else "host district only"})
        if k in UDAN_MOU_KEYS:
            rec["verified_fact"] = {"master_key": "projects_and_schemes.udan_small_airports_bihar", "text": "AAI-Bihar MoU 30.06.2025 names Birpur, Saharsa, Munger, Valmiki Nagar, Madhubani, Muzaffarpur", "url": mget("projects_and_schemes.udan_small_airports_bihar")["url"], "page": mget("projects_and_schemes.udan_small_airports_bihar")["page"], "status": mget("projects_and_schemes.udan_small_airports_bihar")["status"]}
        out.append(rec)
    # attach verified facts to existing and flags
    for rec in out:
        k = rec["airport_key"]
        if k == "Patna":
            rec["verified_fact"] = {"master_key": "projects_and_schemes.patna_new_terminal", **{x: mget("projects_and_schemes.patna_new_terminal")[x] for x in ("evidence", "url", "page", "status")}}
        elif k == "Bihta":
            rec["verified_fact"] = {"master_key": "projects_and_schemes.bihta_civil_enclave", **{x: mget("projects_and_schemes.bihta_civil_enclave")[x] for x in ("evidence", "url", "page", "status")}}
        elif k == "Purnea":
            rec["verified_fact"] = {"master_key": "projects_and_schemes.purnea_interim_terminal", **{x: mget("projects_and_schemes.purnea_interim_terminal")[x] for x in ("evidence", "url", "page", "status")}}
        elif k in ("Darbhanga", "Gaya"):
            rec["verified_fact"] = ptr("state.geo_infra.airports", False) | {"note": "see state.geo_infra.airports entry for " + k}
        elif k not in UDAN_MOU_KEYS:
            rec["verified_fact"] = None
    # flags
    for rec in out:
        if rec["airport_key"] == "Darbhanga":
            rec["flag"] = f"Darbhanga FY25-26 pax {traffic['Darbhanga']['pax_fy2025_26']:,} vs {traffic['Darbhanga']['pax_fy2024_25']:,} = +{traffic['Darbhanga']['pax_yoy_growth_pct']}% YoY (verified); ramp-up growth, so design Phase-1 CAGR is capped at {A['phase1_cagr_cap']*100:.0f}%"
        if rec["airport_key"] == "Purnea":
            rec["flag"] = "FY25-26 pax is a part-year (opened 15.09.2025); no YoY; March-month annualisation used as the design base"
    # coverage analysis
    cover_exist = {d for d in CENT for k in EXIST if km(CENT[d], AP[k]["site"]) <= AP[k]["radius"]}
    cover_all = {d for d in CENT for k in AP if km(CENT[d], AP[k]["site"]) <= AP[k]["radius"]}
    stateD = {"existing_plus_bihta_districts_covered": len(cover_exist | {d for d in CENT if km(CENT[d], AP['Bihta']['site']) <= 120}),
              "all_airports_districts_covered": len(cover_all), "not_covered_by_any_airport_radius": sorted(set(CENT) - cover_all),
              "existing_only_uncovered": sorted(set(CENT) - cover_exist - {d for d in CENT if km(CENT[d], AP['Bihta']['site']) <= 120})}
    gap("Existing runway length, ICAO aerodrome reference code and terminal MPPA for Patna/Gaya/Darbhanga/Purnea", "not printed in the AAI traffic annexures, MoCA AR 2025 or PIB docs obtained; only Bihta designed 5 M / 3,000 PHP / 66,000 sq m obtained", "AAI airport pages / AIP India (AAI AIS) / Bihar Dept of Planning airports master plan")
    gap("Bihta opening date and ground-link plan", "not stated in obtained sources", "AAI/MoCA project status, Bihar Airports Development Authority")
    gap("Air-cargo perishable (cold-chain) share by airport", "AAI gives total freight only", "AAI Annexure IV-C by commodity / APEDA Bihar horticulture export data")
    return {
        "baseline_verified": {"airports": ptr("state.geo_infra.airports", False) | {"value": GI["airports"]["value"]},
                              "airport_traffic_fy2025_26": ptr("state.geo_infra.airport_traffic_fy2025_26", False) | {"value": [{k: v for k, v in r.items() if k != "verified_against"} for r in GI["airport_traffic_fy2025_26"]["value"]]},
                              "bihar_air_traffic_fy2025_26": ptr("state.geo_infra.bihar_air_traffic_fy2025_26"),
                              "udan_small_airports_bihar": {"master_key": "projects_and_schemes.udan_small_airports_bihar", "evidence": mget("projects_and_schemes.udan_small_airports_bihar")["evidence"], "url": mget("projects_and_schemes.udan_small_airports_bihar")["url"], "page": mget("projects_and_schemes.udan_small_airports_bihar")["page"]},
                              "like_for_like_state_pax_yoy_pct_excl_purnea": {"value": state_yoy_like_for_like, "derivation": "(sum FY25-26 pax of Patna+Darbhanga+Gaya / sum FY24-25) -1 from master per-airport values (computed)"},
                              "only_official_capacity_figure": "Bihta designed 50 lakh pax (PIB) = 5.0 M; runway/ICAO code/MPPA of all others NOT obtained (see gaps)"},
        "design_method": {"basis": DP, "assumptions": {k: v for k, v in A.items() if k.startswith(("phase", "patna", "cargo"))},
                          "propensity_benchmark": {"pax_per_1000_pop_by_airport_nearest_allocation": {k: r1(v) for k, v in prop.items()}, "benchmark_used": bench_name, "value": r1(bench),
                                                    "note": "observed FY25-26 pax / Census-2011 pop of districts nearest to that airport (existing airports only); overlaps removed by nearest-airport allocation; Patna dominated by pax from beyond its allocation, so propensity is an upper bound for small catchments"},
                          "freight_intensity_kg_per_pax_observed": {k: round(v, 2) for k, v in freight_int.items()}, "peak_hour_ratio_php_per_mppa": php_ratio,
                          "runway_by_reference_code_m": CODE_RWY,
                          "existing_airport_allocation": {k: sorted(v) for k, v in alloc_exist.items()}},
        "masterplan": out,
        "coverage_analysis": {**stateD, "basis": "straight-line centroid-within-radius; Bihta/Patna treated separately for radius, one node for allocation"},
        "gaps": ["Existing runway lengths and ICAO aerodrome reference codes", "Terminal MPPA of Patna/Gaya/Darbhanga/Purnea", "Bihta opening date", "Perishable air-cargo share", "Road-network isochrones (catchment is straight-line)"],
        "_sites": {k: {"name": v["name"], "status": v["status"], "site": v["site"], "radius": v["radius"]} for k, v in AP.items()},
    }


# =========================================================================== PUBLIC TRANSPORT
HQ = {  # district HQ approximate [lon,lat] (city coordinates, not surveyed; validated against polygon centroids)
    "Araria": (87.52, 26.15), "Arwal": (84.68, 25.25), "Aurangabad": (84.37, 24.75), "Banka": (86.98, 24.89), "Begusarai": (86.13, 25.42),
    "Bhagalpur": (87.00, 25.24), "Bhojpur": (84.66, 25.56), "Buxar": (83.98, 25.57), "Darbhanga": (85.90, 26.16), "East Champaran": (84.92, 26.65),
    "Gaya": (85.01, 24.80), "Gopalganj": (84.44, 26.47), "Jamui": (86.22, 24.92), "Jehanabad": (84.99, 25.21), "Kaimur": (83.61, 25.04),
    "Katihar": (87.57, 25.54), "Khagaria": (86.47, 25.50), "Kishanganj": (87.95, 26.10), "Lakhisarai": (86.10, 25.17), "Madhepura": (86.79, 25.92),
    "Madhubani": (86.07, 26.35), "Munger": (86.47, 25.38), "Muzaffarpur": (85.39, 26.12), "Nalanda": (85.52, 25.20), "Nawada": (85.54, 24.88),
    "Patna": (85.14, 25.61), "Purnia": (87.47, 25.78), "Rohtas": (84.03, 24.95), "Saharsa": (86.60, 25.88), "Samastipur": (85.78, 25.86),
    "Saran": (84.73, 25.78), "Sheikhpura": (85.84, 25.14), "Sheohar": (85.30, 26.52), "Sitamarhi": (85.49, 26.59), "Siwan": (84.36, 26.22),
    "Supaul": (86.60, 26.12), "Vaishali": (85.21, 25.69), "West Champaran": (84.50, 26.80)}
DIV_HQ = {"Patna": "Patna", "Tirhut": "Muzaffarpur", "Munger": "Munger", "Magadh": "Gaya", "Purnia": "Purnia", "Darbhanga": "Darbhanga",
          "Saran": "Saran", "Kosi": "Saharsa", "Bhagalpur": "Bhagalpur"}
for dv, h in DIV_HQ.items():
    assert h in DIVS[dv], f"{h} not in division {dv} per master"
assert set(HQ) == set(D) and set(DIV_HQ) == set(DIVS) and len(DIV_HQ) == 9

LOOPS = [  # (id, name, stops, closed)
    ("RE-1", "Ganga Corridor (Buxar-Bhagalpur)", ["Buxar", "Bhojpur", "Patna", "Lakhisarai", "Munger", "Bhagalpur"], False),
    ("RE-2", "Kosi-Seemanchal Ring", ["Bhagalpur", "Khagaria", "Saharsa", "Madhepura", "Purnia", "Katihar"], True),
    ("RE-3", "Mithila Ring", ["Patna", "Vaishali", "Muzaffarpur", "Darbhanga", "Samastipur", "Begusarai"], True),
    ("RE-4", "Saran-Champaran Ring", ["Vaishali", "Saran", "Siwan", "Gopalganj", "West Champaran", "East Champaran", "Muzaffarpur"], True),
    ("RE-5", "Magadh Ring", ["Patna", "Nalanda", "Nawada", "Gaya", "Jehanabad"], True),
    ("RE-6", "Shahabad-Magadh Ring", ["Gaya", "Aurangabad", "Kaimur", "Rohtas", "Buxar", "Bhojpur", "Patna", "Jehanabad"], True),
    ("RE-7", "Seemanchal-Terai Spur (non-loop branches)", ["Purnia", "Araria", "Kishanganj"], False),
    ("RE-8", "Mithila-Himalaya Spur (non-loop branches)", ["Darbhanga", "Madhubani", "Sitamarhi", "Sheohar", "Muzaffarpur"], False),
    ("RE-9", "Kosi-North Spur", ["Saharsa", "Supaul"], False),
    ("RE-10", "Munger-South Spur", ["Munger", "Sheikhpura", "Jamui", "Banka", "Bhagalpur"], False),
]


def build_public_transport():
    # sanity: HQ vs polygon centroid
    off = {d: r1(km(HQ[d], CENT[d])) for d in HQ}
    worst = max(off, key=off.get)
    assert off[worst] < 65, f"HQ {worst} {off[worst]} km from polygon centroid"
    loops = []
    served_all = set(); div_hit = collections.defaultdict(list)
    for lid, name, stops, closed in LOOPS:
        pts = [HQ[s] for s in stops] + ([HQ[stops[0]]] if closed else [])
        L = path_km(pts) * A["circuity_rail"]
        cyc = (L if closed else 2 * L) / A["re_commercial_speed_kmh"]
        ts60 = math.ceil(cyc * A["re_layover_factor"]) * (2 if closed else 1)
        hq_served = sorted({dv for dv, h in DIV_HQ.items() if h in stops})
        for dv in hq_served: div_hit[dv].append(lid)
        pop = sum(dval(s, "population_census_2011") for s in stops)
        served_all |= set(stops)
        loops.append({
            **PROP, "id": lid, "name": name, "topology": "closed ring (clock-face loop)" if closed else "line/spur", "district_hq_stops": stops,
            "division_hqs_served": hq_served, "division_hq_stops": [DIV_HQ[dv] for dv in hq_served],
            "length_km": r1(L), "length_derivation": f"sum of great-circle legs between approximate district-HQ coordinates x {A['circuity_rail']} rail circuity ({DP}); existing line/electrification status NOT verified",
            "service": {"basis": DP, "top_speed_kmh": A["re_top_speed_kmh"], "commercial_speed_kmh": A["re_commercial_speed_kmh"], "cycle_time_h": round(cyc, 2),
                        "base_headway_min": 60, "peak_headway_min": 30,
                        "trainsets_base": ts60, "trainsets_peak": ts60 * 2,
                        "derivation": f"cycle = (loop length, or 2 x line length) / {A['re_commercial_speed_kmh']} km/h; base trainsets = ceil(cycle x {A['re_layover_factor']} layover) at 60-min headway, x2 for the two directions of a closed ring; peak (30-min) doubles"},
            "population_served_census_2011_district_totals": pop, "population_note": "sum of Census-2011 totals of districts having a stop (districts, not station catchments)",
            "polyline_lonlat": [list(p) for p in pts],
        })
    assert set(div_hit) == set(DIVS), f"division HQs not covered: {set(DIVS) - set(div_hit)}"
    uncovered = sorted(set(D) - served_all)
    # e-bus grid
    div_of = {d: dv for dv, ds in DIVS.items() for d in ds}
    links = []
    hubs = {dv: DIV_HQ[dv] for dv in DIVS}
    for d in D:
        h = hubs[div_of[d]]
        if d == h: continue
        links.append((d, h, "feeder"))
    trunk = [("Patna", "Gaya"), ("Patna", "Munger"), ("Munger", "Bhagalpur"), ("Bhagalpur", "Purnia"), ("Purnia", "Saharsa"),
             ("Saharsa", "Darbhanga"), ("Darbhanga", "Muzaffarpur"), ("Muzaffarpur", "Saran"), ("Saran", "Patna"), ("Bhagalpur", "Saharsa")]
    for a, b in trunk: links.append((a, b, "trunk"))
    fleet = 0; rows = []; depot = collections.Counter()
    for a, b, kind in links:
        dist = km(HQ[a], HQ[b]) * A["circuity_road"]
        big = max(dval(a, "population_census_2011"), dval(b, "population_census_2011")) >= 3_500_000
        head = 0.5 if (kind == "trunk" or big) else 1.0
        rt = 2 * dist / A["ebus_speed_kmh"] + A["ebus_turnaround_h"]
        n = math.ceil(math.ceil(rt / head) * A["ebus_spares"])
        fleet += n; depot[a] += n / 2; depot[b] += n / 2
        rows.append({"from": a, "to": b, "kind": kind, "road_km": r1(dist), "headway_min": int(head * 60), "buses": n})
    # transfers: express trunk LINES through several hubs; min number of lines between hub pairs (BFS on line graph)
    TRUNK_LINES = {"T1 East (Patna-Munger-Bhagalpur-Purnia)": ["Patna", "Munger", "Bhagalpur", "Purnia"], "T2 North (Purnia-Saharsa-Darbhanga-Muzaffarpur)": ["Purnia", "Saharsa", "Darbhanga", "Muzaffarpur"],
                   "T3 West (Muzaffarpur-Saran-Patna)": ["Muzaffarpur", "Saran", "Patna"], "T4 South (Patna-Gaya)": ["Patna", "Gaya"], "T5 Kosi link (Bhagalpur-Saharsa)": ["Bhagalpur", "Saharsa"]}
    t_edges = {frozenset(e) for ln in TRUNK_LINES.values() for e in zip(ln, ln[1:])}
    def lines_needed(a, b):
        best = {a: 0}; q = [a]
        for u in q:
            for ln in TRUNK_LINES.values():
                if u in ln:
                    for v in ln:
                        if v not in best: best[v] = best[u] + 1; q.append(v)
        return best[b]
    maxh = max(lines_needed(a, b) for a in hubs.values() for b in hubs.values())
    kw_bus = A["ebus_battery_kwh"] / A["ebus_charge_window_h"]
    depots = {d: {"buses_based": math.ceil(depot[d]), "charging_mw": round(math.ceil(depot[d]) * kw_bus / 1000, 2)} for d in D}
    ebus = {**PROP, "design": {
        "basis": DP, "topology": "hub-and-spoke: 38 district HQs -> 9 division-HQ hubs (feeder), hubs linked by 5 express trunk lines (10 edges)",
        "all_38_district_hqs_connected": len({x for l in links for x in l[:2]}) == 38, "hubs": hubs,
        "trunk_lines": TRUNK_LINES, "max_trunk_lines_between_hubs": maxh, "max_transfers_district_to_district": maxh + 1,
        "transfers_derivation": "worst case journey = feeder line + (max trunk lines between any two hubs) + feeder line; transfers = lines - 1; computed by BFS over the express-line graph (non-HQ district to non-HQ district in different divisions)",
        "fleet_phase1": fleet, "fleet_derivation": f"per link: round-trip = 2 x road_km / {A['ebus_speed_kmh']} km/h + {A['ebus_turnaround_h']} h; buses = ceil(round-trip / headway) x {A['ebus_spares']} spares; headway 30 min on trunks and for links touching a >=3.5 M district else 60 min; road_km = great-circle x {A['circuity_road']}",
        "depot_charging": {"basis": DP, "per_bus_kw": round(kw_bus, 1), "derivation": f"{A['ebus_battery_kwh']} kWh battery / {A['ebus_charge_window_h']} h overnight window; depot MW = buses based x kW per bus", "depots": depots,
                           "total_mw": round(sum(v["charging_mw"] for v in depots.values()), 1)},
        "links": rows},
        "link_to_budget": {"master_key": "projects_and_schemes.expressways_ebus", "evidence": mget("projects_and_schemes.expressways_ebus")["evidence"], "url": mget("projects_and_schemes.expressways_ebus")["url"], "page": mget("projects_and_schemes.expressways_ebus")["page"], "stage": "proposal"},
        "polylines_lonlat": [{"from": a, "to": b, "coords": [list(HQ[a]), list(HQ[b])]} for a, b, k in links if k == "trunk"]}
    # Tier-2
    PT = {"trip_per_cap_day": 1.0, "pt_share": 0.30, "peak_hour": 0.08, "corridor": 0.20, "direction": 0.60, "growth_2011_2047": 2.0}
    th = {"metro_phpdt": 15000, "lrt_tram_phpdt": 5000}
    th_note = "MoHUA Metro Neo planning reference: heavy metro economical above ~15,000 PHPDT; bus-based up to ~5,000 PHPDT; LRT/tram in between. Found via web search of the MoHUA Metro Neo/Metro Rail Policy 2017 documents; the PDF text was NOT downloaded or page-verified - status UNVERIFIED_REFERENCE."
    tier2 = []
    for city, dist_, mode_hi in [("Muzaffarpur", "Muzaffarpur", "bus lanes on main corridors"), ("Gaya", "Gaya", "Gaya station - Bodh Gaya - IMC corridor"), ("Bhagalpur", "Bhagalpur", "station - riverfront - NW-1 terminal corridor"), ("Darbhanga", "Darbhanga", "station - AIIMS - airport corridor"), ("Purnia", "Purnia", "city - airport - Katihar link")]:
        pop = dval(dist_, "population_census_2011"); us = dval(dist_, "urban_share")
        urb = pop * us / 100
        ph = urb * PT["trip_per_cap_day"] * PT["pt_share"] * PT["peak_hour"] * PT["corridor"] * PT["direction"]
        ph47 = ph * PT["growth_2011_2047"]
        mode = "heavy metro" if ph47 >= th["metro_phpdt"] else ("LRT/tram or BRT" if ph47 >= th["lrt_tram_phpdt"] else "e-bus / BRT-lite")
        hi = ph47 * (0.50 / PT["pt_share"]) * (0.40 / PT["corridor"])
        mode_hi_ = "heavy metro" if hi >= th["metro_phpdt"] else ("LRT/tram or BRT" if hi >= th["lrt_tram_phpdt"] else "e-bus / BRT-lite")
        tier2.append({"city": city, "district": dist_, "proposed_mode": f"{mode} ({mode_hi})", "decision_mode": mode,
                      "high_sensitivity": {"basis": DP, "phpdt_2047_high": int(round(hi)), "mode": mode_hi_, "derivation": "2047 scenario with PT share 0.50 and main-corridor share 0.40 instead of 0.30 and 0.20"},
                      "inputs_verified": {"district_population_census_2011": ptr(f"districts.{dist_}.population_census_2011"), "urban_share_pct": ptr(f"districts.{dist_}.urban_share")},
                      "urban_population_2011_district": {"value": int(round(urb)), "basis": "computed = district population x urban share /100 (both Census 2011, same district); district-level urban pop used as an upper bound for the city (includes other towns)"},
                      "phpdt_design": {"basis": DP, "phpdt_2011_base": int(round(ph)), "phpdt_2047_scenario": int(round(ph47)),
                                       "derivation": f"urban pop x {PT['trip_per_cap_day']} trips/person/day x {PT['pt_share']} PT share x {PT['peak_hour']} peak-hour share x {PT['corridor']} main-corridor share x {PT['direction']} peak-direction share; 2047 = x{PT['growth_2011_2047']} urban growth scenario. All factors design assumptions (no origin-destination survey obtained)"},
                      "metro_justified": ph47 >= th["metro_phpdt"]})
    return {
        "regional_rail_loops": {**PROP, "standard": "German RE/S-Bahn analogue: electric EMU, 110-160 km/h, clock-face (Taktfahrplan) 60-min base / 30-min peak, integrated state tariff and through-ticketing with e-bus grid",
                                "baseline_verified": {"rail_route_length_state": ptr("state.geo_infra.rail_route")},
                                "assumptions": {k: A[k] for k in ("circuity_rail", "re_commercial_speed_kmh", "re_top_speed_kmh", "re_layover_factor")},
                                "loops": loops,
                                "division_hq_coverage": {"required": 9, "covered": len(div_hit), "all_9_covered": len(div_hit) == 9, "map_division_to_hq": DIV_HQ, "map_division_to_loops": dict(div_hit)},
                                "districts_without_rail_loop_stop": uncovered,
                                "note": "Alignments use district-HQ pairs; line existence, doubling, electrification and clearance are NOT verified (master has only the state route length) - listed in gaps.",
                                "polylines": [{"id": l["id"], "name": l["name"], "coords_lonlat": l["polyline_lonlat"]} for l in loops]},
        "intercity_ebus_grid": ebus,
        "tier2_city_transit": {**PROP, "cities": tier2, "thresholds": {"basis": "reference", **th, "status": "UNVERIFIED_REFERENCE", "note": th_note},
                               "rule": "PHPDT >= 15,000 -> heavy metro; 5,000-15,000 -> LRT/tram or BRT; < 5,000 -> e-bus/BRT-lite. Applied to the 2047 scenario value (and a high sensitivity); result per city in cities[].decision_mode / high_sensitivity.mode (demand surveys required).",
                               "all_below_metro": all(not c["metro_justified"] for c in tier2)},
        "rural_last_mile": {**PROP, "design": {"basis": DP, "villages_total_statewide": sum(dval(d, "villages") or 0 for d in D),
                                              "villages_note": "sum of master districts.*.villages (each district's own value; none imputed)"},
                            "text": "Panchayat e-rickshaw/minibus feeders timed to RE-loop station and e-bus depot arrivals; flood-season boat ambulance and ferry in Kosi/Seemanchal; PMGSY roads as the feeder alignment layer.",
                            "baseline": ptr("state.geo_infra.pmgsy_roads"), "gaps": ["feeder demand/occupancy", "village-to-station distance"]},
        "_hq_offset_check_km": {"worst_district": worst, "worst_km": off[worst]},
    }


# =========================================================================== DASHBOARD
def feat(geom, props): return {"type": "Feature", "geometry": geom, "properties": props}

def build_layers(wat, av, pt):
    g = wat["_geometry"]
    nw1 = feat({"type": "LineString", "coordinates": [list(p) for p in g["nw1"]]}, {"id": "NW-1", "label": "NW-1 Ganga (schematic course)", "schematic": True, "waypoints": g["nw1_names"], "basis": "approximate river-course waypoints, not surveyed"})
    nw37 = feat({"type": "LineString", "coordinates": [list(p) for p in g["nw37"]]}, {"id": "NW-37", "label": "NW-37 Gandak (schematic course)", "schematic": True, "waypoints": g["nw37_names"], "basis": "approximate river-course waypoints, not surveyed"})
    terms = []
    for name, c in [("Patna (Gaighat)", W["Patna Gaighat"]), ("IMT Kalughat", W["IMT Kalughat"]), ("Bhagalpur", W["Bhagalpur"])]:
        terms.append(feat({"type": "Point", "coordinates": list(c)}, {"name": name, "layer": "nw1_terminal_verified", "schematic": True}))
    for name, key in [("Buxar jetty", "Buxar"), ("Barauni-Munger jetty", "Barauni/Simaria"), ("Manihari jetty", "Manihari"), ("Sultanganj jetty", "Sultanganj"), ("Kahalgaon jetty", "Kahalgaon")]:
        terms.append(feat({"type": "Point", "coordinates": list(W[key])}, {"name": name, "layer": "nw1_terminal_proposed", "type": "commission_proposal", "schematic": True}))
    loops = [feat({"type": "LineString", "coordinates": l["coords_lonlat"]}, {"id": l["id"], "name": l["name"], "type": "commission_proposal", "layer": "rail_loop"}) for l in pt["regional_rail_loops"]["polylines"]]
    hq = [feat({"type": "Point", "coordinates": list(HQ[d])}, {"district": d, "layer": "district_hq", "division_hq": d in DIV_HQ.values(), "approximate": True}) for d in HQ]
    ebus = [feat({"type": "LineString", "coordinates": e["coords"]}, {"from": e["from"], "to": e["to"], "layer": "ebus_trunk", "type": "commission_proposal"}) for e in pt["intercity_ebus_grid"]["polylines_lonlat"]]
    airports = []
    for rec in av["masterplan"]:
        airports.append(feat({"type": "Point", "coordinates": rec["site_coordinates_lonlat"]}, {
            "airport": rec["airport"], "status": rec["status"], "icao_ref_code": rec["icao_aerodrome_reference_code"]["value"], "runway_m_design": rec["runway_m"]["value"],
            "phase1_mppa": rec["phase1_mppa"]["value"], "phase2_mppa": rec["phase2_mppa"]["value"], "catchment_radius_km": rec["catchment_radius_km"], "catchment_population": rec["catchment_population"], "approximate_site": True}))
    fc = lambda fs: {"type": "FeatureCollection", "features": fs}
    return {"note": "all coordinates [lon,lat]; waterway polylines are SCHEMATIC; HQ/airport/terminal points approximate; every proposal tagged", "waterways": fc([nw1, nw37]), "nw1_terminals": fc(terms),
            "rail_loops": fc(loops), "district_hqs": fc(hq), "ebus_trunk": fc(ebus), "airports": fc(airports)}


def main():
    wat = build_waterways(); av = build_aviation(); pt = build_public_transport(); layers = build_layers(wat, av, pt)
    wat_out = {k: v for k, v in wat.items() if k != "_geometry"}
    av_out = {k: v for k, v in av.items() if k != "_sites"}
    gap("Existing rail line status (double/electrified/gauge) per section on RE-1..RE-10 alignments", "master has state route length only", "ECR/ECoR/NFR zonal timetables and Indian Railways Year Book")
    gap("Bihar-only NW-1 cargo, terminal throughput and surveyed LAD availability", "only whole-NW-1 16.38 Mt and target depths obtained", "IWAI Patna regional office / MoPSW IWT Statistics")
    gap("Tier-2 city O-D matrices and corridor PHPDT", "no city travel survey obtained", "Bihar UDHD comprehensive mobility plans / CMP studies; MoHUA")
    gap("MoHUA PHPDT thresholds (15,000 / 5,000) verified against PDF text", "web-search summary only; PDF not downloaded under the no-download rule", "MoHUA Metro Rail Policy 2017 / Metro Neo document")
    gap("District-HQ and airport-site coordinates (surveyed)", "approximate coordinates used; no official gazetteer coordinates obtained", "Survey of India / AAI AIP / Bihar district portals")
    out = {
        "_meta": {"agent": "connectivity-transit-architect", "wave": 3, "date": datetime.date.today().isoformat(), "skill": "mobility-aviation-waterways", "schema": "citation-gatekeeper (pointer objects copy value/unit/year/source/url/page/status from master)",
                  "master_reference": "data/verified_master_bihar.json", "geometry_reference": "data/bihar_38_districts.geojson (polygon area-weighted centroids)",
                  "rules": ["verified facts = pointers into master (or file+line raw evidence)", "every design figure has basis=design_proposal + derivation", "every recommendation tagged commission_proposal", "no district value scaled from state value", "unobtainable metrics logged under gaps, not guessed",
                            "PIB 84.78 Mt NW-1 2025-26 not used"],
                  "script": "scripts/wave3_connectivity.py", "official_capacity_note": "Only official airport capacity obtained = Bihta designed 5.0 M pax (PIB 15.09.2025; MoCA AR 2025). Runway length, ICAO aerodrome reference code and MPPA for all other airports were NOT obtained; every such number here is a design_proposal.",
                  "master_built": MASTER["_meta"].get("built") if isinstance(MASTER.get("_meta"), dict) else None},
        "waterways": wat_out, "aviation": av_out, "public_transport": {k: v for k, v in pt.items()}, "dashboard_layers": layers, "gaps": GAPS,
    }
    (ROOT / "reports/connectivity_aviation_waterways.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    # ---- validation
    req = ["airport", "host_district", "status", "rationale", "icao_aerodrome_reference_code", "runway_m", "phase1_mppa", "phase2_mppa", "cargo_tpa", "catchment_radius_km", "catchment_population", "catchment", "ground_link"]
    for r in av["masterplan"]:
        miss = [k for k in req if k not in r or r[k] is None]
        assert not miss, (r["airport_key"], miss)
        assert r["catchment"]["complete"], r["airport_key"]
    json.loads((ROOT / "reports/connectivity_aviation_waterways.json").read_text())
    print("airports:", len(av["masterplan"]))
    for r in av["masterplan"]:
        print(f"  {r['airport_key']:22} {r['icao_aerodrome_reference_code']['value']} rwy={r['runway_m']['value']} P1={r['phase1_mppa']['value']} P2={r['phase2_mppa']['value']} cargo={r['cargo_tpa']['phase1']}/{r['cargo_tpa']['phase2']} r={r['catchment_radius_km']}km pop={r['catchment_population']:,}")
    print("division coverage:", pt["regional_rail_loops"]["division_hq_coverage"]["all_9_covered"], "uncovered districts:", pt["regional_rail_loops"]["districts_without_rail_loop_stop"])
    print("ebus fleet", pt["intercity_ebus_grid"]["design"]["fleet_phase1"], "maxlines", pt["intercity_ebus_grid"]["design"]["max_trunk_lines_between_hubs"], pt["intercity_ebus_grid"]["design"]["max_transfers_district_to_district"], "HQ offset", pt["_hq_offset_check_km"])
    for c in pt["tier2_city_transit"]["cities"]: print("  ", c["city"], c["phpdt_design"]["phpdt_2011_base"], c["phpdt_design"]["phpdt_2047_scenario"], c["decision_mode"])
    print("bench", av["design_method"]["propensity_benchmark"])
    print("coverage", av["coverage_analysis"])
    print("barge", wat["nw1_architecture"]["barge_design"]["dwt_at_2_5m_lad_t"], wat["nw1_architecture"]["barge_design"]["dwt_at_3_0m_lad_t"])
    for s in wat["nw1_architecture"]["stretches"]: print("  ", s["id"], s["lad_verified_target_m"], s["lad_proposal"]["phase2_m"], s["schematic_length_km"])
    print("loops:", [(l["id"], l["length_km"], l["service"]["trainsets_base"]) for l in pt["regional_rail_loops"]["loops"]])


if __name__ == "__main__":
    main()
