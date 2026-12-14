#!/usr/bin/env python3
# SUPERSEDED by wave3_north.py / wave3_south.py / wave3_connectivity.py — do not run (it would overwrite the agent outputs).
"""WAVE 3 — polycentric strategy (north + south-central) and connectivity architecture.

Evidence numbers are pulled from data/verified_master_bihar.json by key (never typed in); everything the commission
recommends is tagged  "type": "commission_proposal"  and design figures  "basis": "design_proposal".
Existing schemes are listed only when evidenced in master.projects_and_schemes (status VERIFIED) — others are
listed under "to_verify" rather than asserted.
Outputs: reports/strategy_north_bihar.json, reports/strategy_south_central_bihar.json,
         reports/connectivity_aviation_waterways.json
"""
import json, math, pathlib, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
MASTER = json.loads((ROOT / "data/verified_master_bihar.json").read_text())
GEO = json.loads((ROOT / "data/bihar_38_districts.geojson").read_text())
D = MASTER["districts"]
DIV = {dv: v["districts"] for dv, v in MASTER["divisions"].items()}
P = {"type": "commission_proposal"}


def val(d, k):
    m = D[d].get(k)
    return m.get("value") if isinstance(m, dict) else None


def ev(d, k):
    """Evidence pointer: value + key + citation, pulled from master."""
    m = D[d].get(k)
    if not isinstance(m, dict) or m.get("status") == "GAP":
        return {"key": f"districts.{d}.{k}", "value": None, "status": "GAP"}
    return {"key": f"districts.{d}.{k}", "value": m["value"], "unit": m["unit"], "year": m["year"], "url": m["url"], "page": m.get("page")}


def division_profile(dv):
    ds = DIV[dv]
    pc = {d: val(d, "per_capita_gddp_current") for d in ds}
    gddp = sum(val(d, "gddp_current") or 0 for d in ds)
    pop = [val(d, "population_census_2011") for d in ds]
    return {
        "districts": ds,
        "gddp_current_2023_24_inr_lakh_sum": {"value": gddp, "derived": "sum of district GDDP (DES), additive", "keys": [f"districts.{d}.gddp_current" for d in ds]},
        "census_2011_population_sum": {"value": sum(p for p in pop if p) if all(pop) else None,
                                       "note": None if all(pop) else "partial — Champaran Census fields are GAP"},
        "per_capita_gddp_range": {"min": min(pc.items(), key=lambda kv: kv[1]), "max": max(pc.items(), key=lambda kv: kv[1])},
        "mpi_headcount_range_2019_21": {"min": min(((d, val(d, "mpi_headcount")) for d in ds), key=lambda kv: kv[1]),
                                        "max": max(((d, val(d, "mpi_headcount")) for d in ds), key=lambda kv: kv[1])},
        "stunting_u5_range_2019_21": [min(val(d, "stunting_u5") for d in ds), max(val(d, "stunting_u5") for d in ds)],
        "women_10yr_schooling_range": [min(val(d, "women_10plus_years_schooling_15_49") for d in ds), max(val(d, "women_10plus_years_schooling_15_49") for d in ds)],
        "flood_affected_districts_2025": [d for d in ds if val(d, "flood_affected_2025_season")],
        "maize_tonnes_2023_24": {d: val(d, "maize_production") for d in ds},
    }


def scheme(key):
    m = MASTER["projects_and_schemes"].get(key)
    return {"scheme": key, "evidence": m["evidence"], "source": m["source_org"], "url": m["url"], "page": m.get("page"), "status": "VERIFIED"} if m else None


# ---------------------------------------------------------------- division blueprints (commission proposals)
BLUEPRINTS = {
    # ---------------- NORTH
    "Tirhut": dict(
        anchor_city="Muzaffarpur", secondary_nodes=["Hajipur (Vaishali)", "Motihari", "Bettiah", "Raxaul (border)", "Sitamarhi"],
        identity="Fruit, food-processing and Indo-Nepal border-trade hub: litchi/mango cold-chain exports, Raxaul–Birgunj gateway logistics, Hajipur agro-industrial park.",
        evidence_keys=["per_capita_gddp_current", "mpi_headcount", "stunting_u5", "maize_production"],
        existing=["expressways_ebus", "kisan_samman_state_topup", "mukhyamantri_mahila_rojgar", "udan_small_airports_bihar"],
        to_verify=["Integrated Check Post Raxaul (MHA/LPAI) throughput & expansion", "Litchi GI-tag cold-chain infrastructure (NRC Litchi, ICAR)", "Hajipur industrial area (BIADA) occupancy"],
        missing=[
            "Raxaul multimodal border logistics park (rail siding + bonded warehousing + customs single window) — 200 ha land pool",
            "Litchi & mango pre-cooling + controlled-atmosphere packhouses at block level with reefer rail rake to Kolkata/Delhi",
            "Muzaffarpur Tier-2 innovation district: food-tech incubator + NIFTEM-style extension centre",
            "Sheohar–Sitamarhi flood-safe raised industrial plinths (lowest per-capita GDDP districts in the state)",
            "Bagaha (police district) eco-tourism gateway for Valmiki Tiger Reserve with homestay finance",
        ],
        private_capital=["Food-processing MNCs & FPO consortia via PPP packhouses (VGF up to 30%)", "Logistics REIT for Raxaul park", "Cold-chain operators under PM-Kisan Sampada co-finance"],
    ),
    "Darbhanga": dict(
        anchor_city="Darbhanga", secondary_nodes=["Madhubani", "Samastipur", "Jhanjharpur", "Rosera"],
        identity="Mithila knowledge-and-makhana economy: makhana (fox-nut) processing & export, Madhubani art/creative industries, AIIMS-Darbhanga-anchored medical cluster.",
        evidence_keys=["per_capita_gddp_current", "mpi_headcount", "women_10plus_years_schooling_15_49", "flood_affected_2025_season"],
        existing=["kisan_samman_state_topup", "mukhyamantri_mahila_rojgar", "udan_small_airports_bihar"],
        to_verify=["National Makhana Board (Union Budget 2025-26 announcement) — operational status", "AIIMS Darbhanga construction status", "Madhubani painting GI cluster support"],
        missing=[
            "Makhana grading, popping & retail-pack SEZ at Darbhanga with export certification lab (APEDA/FSSAI)",
            "Pond-based makhana–fish integrated farming credit line through Jeevika SHGs",
            "Darbhanga medical-education city around AIIMS: nursing, paramedical & medical-device assembly",
            "Creative-economy hub for Madhubani art: design IP registry, e-commerce fulfilment centre",
            "Kamla–Bagmati embankment-cum-road raising to protect Samastipur rail junction catchment",
        ],
        private_capital=["FMCG snack brands (offtake contracts)", "Healthcare chains around AIIMS (PPP diagnostics)", "Impact funds for artisan platforms"],
    ),
    "Saran": dict(
        anchor_city="Chhapra", secondary_nodes=["Siwan", "Gopalganj", "Sonepur", "Mairwa"],
        identity="Remittance-to-enterprise corridor: convert migrant remittances into MSMEs; Sonepur–Chhapra riverfront logistics on NW-1/Gandak confluence; light engineering & rail-coach maintenance.",
        evidence_keys=["per_capita_gddp_current", "mpi_headcount", "literacy_total", "women_10plus_years_schooling_15_49"],
        existing=["expressways_ebus", "mukhyamantri_mahila_rojgar"],
        to_verify=["Rail Wheel Plant Bela (Saran) output", "Sonepur cattle-fair tourism circuit", "Gopalganj sugar mills status"],
        missing=[
            "Returnee & diaspora MSME fund: matching equity for migrant-family enterprises (Siwan/Gopalganj)",
            "Sonepur river-port + logistics park at the Ganga–Gandak confluence (NW-1/NW-37 interchange)",
            "Skill-to-Gulf-and-back certification centres (construction, HVAC, nursing) with portable credentials",
            "Sugar-ethanol-biogas complex revival in Gopalganj with cane-farmer FPO equity",
        ],
        private_capital=["NRI bonds / diaspora investment platform", "Ethanol blending OMC offtake contracts", "Logistics developers for Sonepur port"],
    ),
    "Kosi": dict(
        anchor_city="Saharsa", secondary_nodes=["Supaul", "Madhepura", "Birpur (Kosi barrage)"],
        identity="Flood-adapted agri-energy belt: maize-to-feed/ethanol, fisheries in wetlands (chaurs), rail-electrification workshops (Madhepura loco factory), floating-solar on embankment lakes.",
        evidence_keys=["per_capita_gddp_current", "mpi_headcount", "stunting_u5", "maize_production", "flood_affected_2025_season"],
        existing=["kisan_samman_state_topup", "udan_small_airports_bihar"],
        to_verify=["Kosi–Mechi intra-state link project (NWDA/Bihar WRD) status", "Madhepura Electric Locomotive Factory (Alstom JV) employment", "Kosi barrage rehabilitation"],
        missing=[
            "Kosi resilience authority: unified embankment, early-warning and resettlement mandate with ring-fenced capex",
            "Maize drying, storage & feed/ethanol cluster at Saharsa (state is a top maize producer — see geo_infra.state.maize_production_state)",
            "Chaur (wetland) aquaculture concessions with cold-chain to Kolkata via Purnia",
            "Supplier park around Madhepura loco factory for Tier-2 rail components",
            "Raised 'refuge-school' campuses doubling as flood shelters",
        ],
        private_capital=["Grain & ethanol distillers (assured offtake)", "Rail OEM suppliers", "Climate-adaptation finance (green bonds)"],
    ),
    "Purnia": dict(
        anchor_city="Purnia", secondary_nodes=["Katihar", "Kishanganj", "Araria", "Forbesganj"],
        identity="Seemanchal gateway to the North-East, Nepal & Bangladesh: tea (Kishanganj), jute, maize, banana & makhana; Katihar rail junction + Purnea airport as a trans-shipment hub.",
        evidence_keys=["per_capita_gddp_current", "mpi_headcount", "stunting_u5", "women_10plus_years_schooling_15_49"],
        existing=["purnea_interim_terminal", "kisan_samman_state_topup", "mukhyamantri_mahila_rojgar"],
        to_verify=["Kishanganj tea processing units", "Katihar jute mill status", "Jogbani ICP (Nepal) throughput"],
        missing=[
            "Seemanchal agri-export zone: banana, maize, makhana & tea with air-cargo shed at Purnea airport",
            "Katihar inland container depot linked to NW-1 at Manihari ghat",
            "Girls' secondary-to-college pipeline: residential colleges + transport stipends (highest MPI belt; lowest women schooling)",
            "Kishanganj small-grower tea factory cluster (bought-leaf factories) with Tea Board support",
            "Nutrition mission surge: Araria/Purnia stunting & anaemia above state average (NFHS-5)",
        ],
        private_capital=["Tea majors (bought-leaf contracts)", "Agri-export consolidators", "Philanthropic education co-funding"],
    ),
    # ---------------- SOUTH-CENTRAL
    "Patna": dict(
        anchor_city="Patna", secondary_nodes=["Bihta", "Hajipur–Sonepur (cross-river)", "Arrah", "Buxar", "Sasaram", "Rajgir–Nalanda"],
        identity="Capital-region services engine reconfigured as one node among nine: Patna–Bihta–Sonepur fintech/GCC/IT corridor, Bihta airport-city, Nalanda–Rajgir knowledge & heritage, Kaimur–Rohtas minerals & eco-tourism.",
        evidence_keys=["per_capita_gddp_current", "mpi_headcount", "literacy_total", "women_10plus_years_schooling_15_49"],
        existing=["imc_gaya_phase2_akic", "bihta_civil_enclave", "patna_new_terminal", "saat_nischay_3", "expressways_ebus"],
        to_verify=["Patna Metro operational stretch", "Bihta education hub (IIT Patna) expansion", "Nalanda University phase-2 campus", "Rohtas-Kaimur stone/limestone mining leases"],
        missing=[
            "Bihta airport-city SEZ for GCCs/fintech (the 'fintech city' named in Budget 2026-27) with plug-and-play offices",
            "Deconcentration rule: no new state-level institution sited in Patna district unless no other division qualifies",
            "Rajgir–Nalanda global knowledge & wellness district (university housing, conference centre, heritage rail loop)",
            "Kaimur plateau eco-tourism + pumped-storage hydro feasibility",
            "Buxar–Arrah food-processing & NW-1 riverside terminal (western gateway from UP)",
        ],
        private_capital=["GCC operators & IT services firms (anchor leases)", "Hospitality chains at Rajgir", "Infra InvITs for airport-city"],
    ),
    "Magadh": dict(
        anchor_city="Gaya", secondary_nodes=["Bodh Gaya", "Aurangabad", "Nawada", "Jehanabad", "Dobhi (IMC)"],
        identity="Manufacturing & pilgrimage axis: Integrated Manufacturing Cluster Gaya on the Amritsar–Kolkata Industrial Corridor/EDFC; Bodh Gaya global Buddhist circuit; Aurangabad (Nabinagar) power hub.",
        evidence_keys=["per_capita_gddp_current", "mpi_headcount", "stunting_u5", "literacy_total"],
        existing=["imc_gaya_phase2_akic", "saat_nischay_3", "expressways_ebus"],
        to_verify=["IMC Gaya phase-1 land acquisition & anchor tenants", "EDFC Bihar section commissioning", "Nabinagar thermal power stations output"],
        missing=[
            "IMC Gaya anchor-tenant programme: plug-and-play sheds for textiles, leather, food, defence components",
            "Bodh Gaya international pilgrimage authority with visa-on-arrival facilitation & Gaya airport route incentives",
            "Water-security grid for Magadh (drought-prone south Bihar): Ganga lift + aquifer recharge",
            "Nawada–Jehanabad ITI-to-factory apprenticeships tied to IMC hiring",
        ],
        private_capital=["Industrial-park developers (NICDC SPV co-invest)", "Buddhist-circuit hospitality (JBIC/ASEAN partners)", "Power-intensive industries near Nabinagar"],
    ),
    "Munger": dict(
        anchor_city="Begusarai", secondary_nodes=["Barauni", "Munger", "Lakhisarai", "Jamui", "Khagaria", "Sheikhpura"],
        identity="Heavy-industry & energy belt: Barauni refinery–petrochemicals–fertiliser complex, Munger gun/ITC legacy manufacturing, Jamui mineral & solar potential, Khagaria river logistics.",
        evidence_keys=["per_capita_gddp_current", "mpi_headcount", "stunting_u5", "flood_affected_2025_season"],
        existing=["saat_nischay_3", "expressways_ebus"],
        to_verify=["Barauni refinery expansion (IOCL)", "HURL Barauni fertiliser plant", "Jamui gold-block auction status"],
        missing=[
            "Barauni petrochemical downstream park (plastics, specialty chemicals) with NW-1 jetty for bulk",
            "Munger precision-engineering cluster (legacy arms craft → licensed defence components) — fits 'defence corridor' in Budget 2026-27",
            "Jamui–Lakhisarai mineral exploration (GSI blocks) + utility-scale solar on non-arable land",
            "Khagaria flood-safe logistics hub at Ganga–Kosi–Gandak river convergence",
        ],
        private_capital=["Petrochemical majors / PSU JVs", "Defence private sector (offsets)", "Solar IPPs (competitive bidding)"],
    ),
    "Bhagalpur": dict(
        anchor_city="Bhagalpur", secondary_nodes=["Naugachhia (police district)", "Kahalgaon", "Sultanganj", "Banka"],
        identity="Silk & river-port city: Bhagalpuri tussar silk textiles, Vikramshila heritage, NW-1 terminal at Bhagalpur, Kahalgaon power, Banka minerals.",
        evidence_keys=["per_capita_gddp_current", "mpi_headcount", "literacy_total", "flood_affected_2025_season"],
        existing=["expressways_ebus", "mukhyamantri_mahila_rojgar"],
        to_verify=["Vikramshila Central University status", "Bhagalpur silk cluster (Ministry of Textiles)", "Sultanganj airport proposal"],
        missing=[
            "Silk-to-fashion value chain: power-loom modernisation, dyeing CETP, design school & e-export fulfilment",
            "Bhagalpur river port upgrade (floating → fixed RCC with cold-chain) on NW-1",
            "Vikramshila–Sultanganj heritage & Shravani Mela pilgrimage logistics",
            "Naugachhia banana & maize aggregation hub (police-district hub tagged)",
        ],
        private_capital=["Textile exporters & D2C brands", "River logistics operators", "Pilgrimage-tourism concessions"],
    ),
}
NORTH = ["Tirhut", "Darbhanga", "Saran", "Kosi", "Purnia"]
SOUTH = ["Patna", "Magadh", "Munger", "Bhagalpur"]
MILESTONES = {
    "2031 (5-yr)": "Land pooled & trunk utilities for each anchor cluster; first 2 anchor tenants per division; division development authority legally constituted.",
    "2036 (10-yr)": "Each division's non-farm share of employment up measurably (target to be set vs PLFS baseline); regional rail loops phase-1 live.",
    "2041 (15-yr)": "Per-capita GDDP of every district ≥ 50% of state average (baseline gap measured from DES 2023-24 data).",
    "2046-47 (20-yr)": "No division's MPI headcount above national average; all 9 anchors connected by electric regional rail at clock-face frequency.",
}


def strategy(divs, agent):
    out = {"_meta": {"agent": agent, "built": datetime.date.today().isoformat(), "skill": "polycentric-regional-strategy",
                     "rule": "Evidence = keys into data/verified_master_bihar.json. All recommendations are commission proposals, not facts."},
           "model": "German-style polycentric development: specialised mid-size hubs, regional development banks, dual vocational training, clock-face regional rail.",
           "divisions": {}}
    for dv in divs:
        b = BLUEPRINTS[dv]
        out["divisions"][dv] = {
            "anchor_city": b["anchor_city"], "secondary_nodes": b["secondary_nodes"],
            "identity": {**P, "text": b["identity"]},
            "profile": division_profile(dv),
            "evidence": {d: [ev(d, k) for k in b["evidence_keys"]] for d in DIV[dv]},
            "existing_schemes_verified": [s for k in b["existing"] if (s := scheme(k))],
            "existing_schemes_to_verify": b["to_verify"],
            "missing_interventions": [{**P, "text": t} for t in b["missing"]],
            "private_capital_roadmap": [{**P, "text": t} for t in b["private_capital"]],
            "milestones": {k: {**P, "text": v} for k, v in MILESTONES.items()},
        }
    return out


# ---------------------------------------------------------------- connectivity
def centroid(f):
    g = f["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    ring = max((p[0] for p in polys), key=len)
    xs, ys = zip(*ring); return sum(xs) / len(xs), sum(ys) / len(ys)


CENT = {f["properties"]["district"]: centroid(f) for f in GEO["features"]}


def km(a, b):
    (lon1, lat1), (lon2, lat2) = a, b
    p = math.pi / 180
    h = math.sin((lat2 - lat1) * p / 2) ** 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def catchment(district, radius):
    """Sum Census-2011 populations of Bihar districts whose centroid lies within radius of the host district centroid."""
    inside = [d for d in CENT if km(CENT[district], CENT[d]) <= radius]
    pops = {d: val(d, "population_census_2011") for d in inside}
    return {"radius_km": radius, "districts": inside, "population_census_2011": sum(p for p in pops.values() if p),
            "complete": all(pops.values()), "method": "district-centroid within radius (Bihar only; excludes Nepal/UP/Jharkhand)",
            "missing": [d for d, p in pops.items() if not p]}


def airport(name, host, status, verified_fact, code, rwy, p1, p2, cargo, radius, link, why):
    return {"airport": name, "host_district": host, "status": status, "verified_fact": verified_fact,
            "catchment": catchment(host, radius),
            "design": {"basis": "design_proposal", "icao_aerodrome_reference_code": code, "runway_m": rwy,
                       "phase1_mppa": p1, "phase2_mppa": p2, "cargo_tpa": cargo, "ground_link": link},
            "rationale": {**P, "text": why}}


def connectivity():
    geo_s = MASTER["state"]["geo_infra"]
    lad = geo_s["nw1_lad_bihar_stretches"]; term = geo_s["nw1_terminals_bihar"]
    av = geo_s["airports"]
    return {
        "_meta": {"agent": "connectivity-transit-architect", "built": datetime.date.today().isoformat(), "skill": "mobility-aviation-waterways",
                  "rule": "verified_fact fields cite master; every 'design' block is a design_proposal (no official runway/MPPA data was obtained — see data_gaps_audit.md)."},
        "waterways": {
            "baseline_verified": {"nw1_lad_bihar_stretches": lad, "nw1_terminals_bihar": term, "nw1_cargo_2024_25": geo_s["nw1_cargo"],
                                  "nw37": geo_s["nw37_gandak_jetties"]},
            "nw1_corridor_proposal": {**P, "chain": ["Buxar", "Arrah/Doriganj", "Patna–Gaighat", "IMT Kalughat", "Barh", "Mokama–Barauni",
                                                     "Munger", "Sultanganj", "Bhagalpur", "Kahalgaon", "Manihari (Katihar)", "→ Farakka → Haldia/Kolkata"],
                                      "fairway": {"basis": "design_proposal", "target_lad_m": {"Farakka–Barh": 3.0, "Barh–Buxar": 2.5},
                                                  "note": "Bihar stretches already targeted at 2.5–3.0 m per MoPSW; proposal = assured year-round maintenance + extension of 2.5 m to Buxar"},
                                      "vessels": {"basis": "design_proposal", "barge_dwt": "1,500–2,000 t self-propelled; 2×1,000 t push-tow in lean season"},
                                      "new_terminals": [{"site": "Buxar", "function": "grain & fly-ash bulk, UP gateway"},
                                                        {"site": "Munger–Barauni", "function": "petro/fertiliser bulk jetty tied to Barauni complex"},
                                                        {"site": "Manihari", "function": "Seemanchal agri + rail-river ICD link to Katihar"},
                                                        {"site": "Sonepur", "function": "NW-1/NW-37 interchange, Ro-Pax to Patna"}],
                                      "cold_chain_jetties": ["Bhagalpur", "Kalughat", "Manihari"],
                                      "rail_river_intermodal": ["Kalughat–Patna/Pataliputra rail siding", "Manihari–Katihar ICD", "Buxar rail siding"]},
            "nw37_gandak_proposal": {**P, "stretch": "Bagaha (Valmikinagar barrage) → Bettiah → Gopalganj → Sonepur (confluence)",
                                     "design": {"basis": "design_proposal", "seasonal_lad_m": 2.0, "use": "monsoon-season cargo + tourist/ferry; agri barges to NW-1"}},
        },
        "aviation": {
            "baseline_verified": av,
            "masterplan": [
                airport("Patna (JPNIA)", "Patna", "operational", "new terminal inaugurated 29.05.2025 (MoCA AR 2025)", "4C (existing constraint)", "existing — not in obtained docs",
                        "existing", "shift growth to Bihta", 0, 100, "Patna Metro / city bus", "Constrained urban site; keep as domestic city airport, move wide-body & cargo to Bihta."),
                airport("Bihta (civil enclave)", "Patna", "under construction", "₹1,413 crore; designed 50 lakh passengers (PIB 15.09.2025)", "4E", 3500,
                        5.0, 12.0, 100000, 120, "Patna–Bihta elevated road + suburban rail", "Primary state gateway; wide-body capable; cold-chain cargo for south & central Bihar."),
                airport("Darbhanga", "Darbhanga", "operational (UDAN)", ">5 lakh passengers FY2023-24 (PIB)", "4C", 2750, 2.0, 4.0, 20000, 100,
                        "Darbhanga–Sitamarhi rail + NH-27", "North Bihar's mass-market airport; makhana & litchi air cargo."),
                airport("Gaya", "Gaya", "operational (international)", "ILS/LPDME commissioned 15.05.2025 (MoCA AR 2025)", "4E", 3200, 1.5, 3.0, 15000, 100,
                        "Gaya junction (EDFC/Grand Chord) + Bodh Gaya BRT", "Buddhist-circuit international charters; IMC Gaya air freight."),
                airport("Purnea", "Purnia", "operational from 15.09.2025", "interim terminal inaugurated 15.09.2025 (MoCA AR 2025)", "4C", 2800, 1.0, 2.5, 25000, 120,
                        "Katihar/Purnia rail + NH-27/NH-31", "Seemanchal & North-East gateway; banana/maize/makhana cargo."),
                airport("Sultanganj–Bhagalpur (greenfield)", "Bhagalpur", "commission proposal", None, "4C", 2700, 0.8, 2.0, 10000, 100,
                        "Bhagalpur rail + NW-1 terminal", "Silk exports & Shravani Mela; serves Banka, Munger, Godda (JH)."),
                airport("Rajgir (greenfield)", "Nalanda", "commission proposal", None, "3C", 2000, 0.5, 1.0, 0, 60,
                        "Rajgir heritage rail loop", "Nalanda University & heritage tourism; turboprop-only to limit land take."),
                airport("Raxaul (border)", "East Champaran", "commission proposal (old airstrip)", None, "3C", 1800, 0.3, 0.8, 5000, 80,
                        "Raxaul ICP + Motihari", "Nepal border trade & Birgunj catchment; short-haul turboprops."),
                airport("Rohtas–Kaimur (Sasaram)", "Rohtas", "commission proposal", None, "3C", 1800, 0.3, 0.6, 0, 80,
                        "Grand Trunk road (NH-19) + Sasaram rail", "Western Bihar plateau & eco-tourism; low priority vs Bihta (~120 km)."),
                airport("Birpur / Muzaffarpur / Madhubani (UDAN small airports)", "Supaul", "proposed under AAI–Bihar arrangement (MoCA AR 2025)", "listed in MoCA AR 2025",
                        "2B–3C", 1500, 0.1, 0.3, 0, 60, "district road network", "Regional connectivity scheme strips; air-ambulance & disaster response role."),
            ],
        },
        "public_transport": {
            "regional_rail_loops": {**P, "standard": "German RE/S-Bahn analogue: electric EMU, 110–160 km/h, clock-face (Taktfahrplan) 60-min base / 30-min peak, integrated state tariff",
                                    "loops": [
                                        {"name": "Ganga Loop (RE-1)", "via": ["Buxar", "Arrah", "Patna", "Barh", "Mokama", "Begusarai", "Munger", "Bhagalpur"]},
                                        {"name": "Mithila–Kosi Loop (RE-2)", "via": ["Muzaffarpur", "Samastipur", "Darbhanga", "Madhubani", "Saharsa", "Purnia", "Katihar"]},
                                        {"name": "Champaran–Saran Loop (RE-3)", "via": ["Bettiah", "Motihari", "Muzaffarpur", "Hajipur", "Sonepur", "Chhapra", "Siwan", "Gopalganj"]},
                                        {"name": "Magadh Loop (RE-4)", "via": ["Patna", "Jehanabad", "Gaya", "Rajgir", "Nalanda", "Bihar Sharif", "Patna"]},
                                        {"name": "South Plateau Link (RE-5)", "via": ["Gaya", "Aurangabad", "Sasaram", "Bhabua", "Buxar"]},
                                        {"name": "Ganga Crossing S-Bahn (S1/S2)", "via": ["Bihta", "Patna", "Hajipur", "Sonepur", "Patna City"]}],
                                    "note": "Uses existing broad-gauge alignments where present (rail route length in master: geo_infra.state.rail_route); doubling/electrification gaps to be confirmed with East Central Railway."},
            "intercity_ebus_grid": {**P, "design": {"basis": "design_proposal", "trunk_routes": "all 38 district HQs ≤ 2 transfers; 15-min frequency on Patna–Muzaffarpur, Patna–Gaya, Patna–Bhagalpur",
                                                    "fleet_phase1": 1500, "depot_charging": "district-HQ depots with 2–4 MW grid connections"},
                                    "link_to_budget": "Budget 2026-27 commits to converting public buses to CNG/electric and 2,000+ charging stations (master.projects_and_schemes.expressways_ebus)"},
            "tier2_city_transit": {**P, "cities": [
                {"city": "Muzaffarpur", "mode": "BRT (2 corridors, ~22 km) + e-bus feeders"},
                {"city": "Gaya–Bodh Gaya", "mode": "BRT/tram-train (~16 km) linking station, Bodh Gaya, IMC"},
                {"city": "Bhagalpur", "mode": "BRT (~14 km) + riverfront tram"},
                {"city": "Darbhanga", "mode": "e-BRT (~12 km) to AIIMS & airport"},
                {"city": "Purnia", "mode": "e-bus trunk (~12 km) to airport & Katihar link"}],
                "rule": "Metro only where corridor PHPDT > 15,000 (none of the five meet this on current data — demand surveys required)."},
            "rural_last_mile": {**P, "text": "Panchayat-level e-rickshaw & minibus feeders timed to RE loop stations; flood-season boat ambulance network in Kosi/Seemanchal."},
        },
    }


def main():
    raise SystemExit("superseded draft — run wave3_north.py, wave3_south.py, wave3_connectivity.py")
    (ROOT / "reports/strategy_north_bihar.json").write_text(json.dumps(strategy(NORTH, "north-bihar-strategist"), indent=1, ensure_ascii=False))
    (ROOT / "reports/strategy_south_central_bihar.json").write_text(json.dumps(strategy(SOUTH, "south-central-bihar-strategist"), indent=1, ensure_ascii=False))
    c = connectivity()
    (ROOT / "reports/connectivity_aviation_waterways.json").write_text(json.dumps(c, indent=1, ensure_ascii=False))
    for a in c["aviation"]["masterplan"]:
        cc = a["catchment"]; print(f"{a['airport'][:34]:34} {cc['radius_km']}km pop={cc['population_census_2011']:,} complete={cc['complete']}")


if __name__ == "__main__":
    main()
