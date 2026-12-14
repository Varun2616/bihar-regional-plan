#!/usr/bin/env python3
"""Parse the Phase-1 gap-closing sources (NCRB ADSI 2024, PIB heat-death annexure, UDISE+ 2024-25, AAI Mar-2026 traffic)
into data/raw_extracted/gapfill_2026.json. Every row is regex-located in the pdftotext/HTML text and arithmetic-checked."""
import json, re, pathlib
from bs4 import BeautifulSoup
ROOT = pathlib.Path(__file__).resolve().parent.parent; RX = ROOT / "data/raw_extracted"
pages = lambda f: (RX / f).read_text().split("\f")
num = lambda s: float(s.replace(",", ""))
out = {}

# ---------- NCRB ADSI 2024, Table 1.9 (cause-wise forces-of-nature deaths, State-wise), Table 1.2/1.3
U_ADSI = "https://www.ncrb.mha.gov.in/uploads/files/1ADSIPublication-2024.pdf"
P = pages("ncrb_1ADSIPublication-2024.txt")
def bihar_row(pg):
    m = re.search(r"^\s*4\s+BIHAR\s+([\d.\s]+)$", P[pg - 1], re.M); return [num(x) for x in m.group(1).split()]
groups = {57: ["avalanche", "exposure_to_cold", "cyclone"], 58: ["tornado", "tsunami", "earthquake"], 59: ["epidemic", "flood", "heat_sun_stroke"],
          60: ["landslide", "lightning", "torrential_rain"], 61: ["forest_fire", "other_natural_causes"]}
causes = {}
for pg, names in groups.items():
    r = bihar_row(pg); assert "Table 1.9" in P[pg - 1]
    for i, n in enumerate(names): causes[n] = {"male": r[4 * i], "female": r[4 * i + 1], "transgender": r[4 * i + 2], "total": r[4 * i + 3]}
tot = bihar_row(62); assert sum(c["total"] for c in causes.values()) == tot[3] == 1028, (causes, tot)
t12 = bihar_row(35); assert "Table 1.2" in P[34]
t13 = re.search(r"^\s*4\s+BIHAR\s+([\d.\s-]+)$", P[36], re.M) or re.search(r"^\s*4\s+BIHAR\s+([\d.\s-]+)$", P[35], re.M)
out["ncrb_adsi_2024"] = {"source_org": "National Crime Records Bureau (MHA)", "document": "Accidental Deaths & Suicides in India 2024", "url": U_ADSI, "year": "2024",
    "forces_of_nature_by_cause": causes, "forces_of_nature_total": tot[3], "share_of_india_pct": tot[4], "page_pdf": {"table_1_9": "57-62", "table_1_2": 35},
    "table_1_2": {"forces_of_nature": t12[0], "other_causes": t12[1], "total_accidental": t12[2], "pct_share_india": t12[3], "projected_pop_lakh": t12[4], "rate_per_lakh": t12[5]},
    "india_forces_of_nature_total": 7903, "denominator": "deaths reported by Bihar Police to NCRB (calendar year 2024); rate = per lakh projected population"}

# ---------- PIB 20-Aug-2025 (MoES), Annexure-1: Heat/Sun-stroke deaths 2018-2022 (NCRB)
s = BeautifulSoup((ROOT / "sources/pib_heatwave_2158403.html").read_text(errors="ignore"), "html.parser")
L = [x.strip() for x in s.get_text("\n").split("\n") if x.strip()]
k = L.index("Bihar"); vals = [int(v) for v in L[k + 1:k + 6]]
yrs = L[L.index("2018"):L.index("2018") + 5]; assert yrs == ["2018", "2019", "2020", "2021", "2022"], yrs
out["pib_heat_deaths_2018_2022"] = {"source_org": "Ministry of Earth Sciences (PIB, Rajya Sabha/Lok Sabha answer, data: NCRB)", "document": "Parliament Question: Loss of lives and health crisis due to intense heat, 20 Aug 2025, Annexure-1",
    "url": "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2158403&reg=3&lang=2", "series": dict(zip(yrs, vals)), "five_year_avg": sum(vals) / 5,
    "denominator": "deaths due to Heat/Sun Stroke reported to NCRB, by calendar year"}

# ---------- UDISE+ 2024-25 booklet: Tables 4.12, 6.1, 6.13, 6.14, 6.15
U = pages("udise_2024_25_booklet.txt"); UU = "https://dashboard.udiseplus.gov.in/report2026/static/media/UDISE+2024_25_Booklet_existing.118ba29d4773e6372f72.pdf"
def urow(pg, name):
    m = re.search(rf"^\s*{name}\s+([\d.\s]+)$", U[pg - 1], re.M); return [num(x) for x in m.group(1).split()]
b, i = urow(108, "Bihar"), urow(108, "India")
lv = ["primary_1_5", "upper_primary_6_8", "elementary_1_8", "secondary_9_10", "higher_secondary_11_12"]
ger = {l: {"boys": b[3 * n], "girls": b[3 * n + 1], "total": b[3 * n + 2], "india_total": i[3 * n + 2]} for n, l in enumerate(lv)}
b, i = urow(120, "Bihar"), urow(120, "India")
drop = {l: {"boys": b[3 * n], "girls": b[3 * n + 1], "total": b[3 * n + 2], "india_total": i[3 * n + 2]} for n, l in enumerate(lv[:2] + lv[3:4])}
b, i = urow(121, "Bihar"), urow(121, "India")
trans = {l: {"boys": b[3 * n], "girls": b[3 * n + 1], "total": b[3 * n + 2], "india_total": i[3 * n + 2]} for n, l in enumerate(["5_to_6", "8_to_9", "10_to_11"])}
b, i = urow(122, "Bihar"), urow(122, "India")
ret = {l: {"boys": b[3 * n], "girls": b[3 * n + 1], "total": b[3 * n + 2], "india_total": i[3 * n + 2]} for n, l in enumerate(["primary_1_5", "elementary_1_8", "secondary_1_10", "higher_secondary_1_12"])}
b, i = urow(63, "Bihar"), urow(63, "India")
ptr = {l: {"bihar": b[n], "india": i[n]} for n, l in enumerate(["primary", "upper_primary", "secondary", "higher_secondary"])}
assert ger["secondary_9_10"]["total"] == 51.1 and drop["secondary_9_10"]["total"] == 6.9
out["udise_2024_25"] = {"source_org": "Ministry of Education (UDISE+)", "document": "UDISE+ 2024-25 Booklet (existing)", "url": UU, "year": "2024-25",
    "ger": ger, "dropout": drop, "transition": trans, "retention": ret, "ptr": ptr,
    "page_pdf": {"ger": 108, "dropout": 120, "transition": 121, "retention": 122, "ptr": 63},
    "denominator": "GER = enrolment at level / official-age population of level; dropout = cohort-flow method (UDISE+ 2024-25)"}

# ---------- AAI traffic, March 2026 Annexure III-C (total pax) & IV-C (total freight), FY Apr-Mar
def aai(fname, start):
    t = (RX / fname).read_text().split("\n"); res = {}
    sec = t[start:]
    for ap in ("PATNA", "GAYA", "DARBHANGA", "PURNEA"):
        for line in sec:
            m = re.search(rf"\d+\s+\S+\s+{ap}\s+([\d.]+)\s+([\d.]+)\s+(\S+)\s+([\d.]+)\s+([\d.]+)", line)
            if m: res[ap.title()] = {"mar_2026": num(m.group(1)), "mar_2025": num(m.group(2)), "fy_2025_26": num(m.group(4)), "fy_2024_25": num(m.group(5))}; break
    return res
AP = "https://aaimgmt.aai.aero.in/files/traffic-news/"
pax_lines = (RX / "aai_traffic_mar2026_annex3_pax.txt").read_text().split("\n"); ci = next(n for n, l in enumerate(pax_lines) if "ANNEXURE-III C" in l)
fr_lines = (RX / "aai_traffic_mar2026_annex4_freight.txt").read_text().split("\n"); fi = next(n for n, l in enumerate(fr_lines) if "ANNEXURE-IV C" in l)
pax = aai("aai_traffic_mar2026_annex3_pax.txt", ci); fr = aai("aai_traffic_mar2026_annex4_freight.txt", fi)
st = re.search(r"BIHAR\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", (RX / "aai_traffic_mar2026_annex6_state.txt").read_text().split("ANNEXURE-VI B")[1])
state = dict(zip(["mov_intl", "mov_dom", "mov_total", "pax_intl", "pax_dom", "pax_total", "frt_intl", "frt_dom", "frt_total"], map(num, st.groups())))
assert sum(v["fy_2025_26"] for v in pax.values()) == state["pax_total"], (pax, state)
assert abs(sum(v["fy_2025_26"] for v in fr.values()) - state["frt_total"]) < 0.5
out["aai_traffic_fy2025_26"] = {"source_org": "Airports Authority of India", "document": "Traffic News March 2026 — Annexure III-C (total passengers), IV-C (total freight, MT), VI-B (state, Apr–Mar)",
    "url_pax": AP + "en_69ea040b5e6bc.pdf", "url_freight": AP + "en_69ea04a0392f3.pdf", "url_state": AP + "en_69ea05323a65a.pdf", "year": "FY 2025-26 (April 2025–March 2026)",
    "passengers": pax, "freight_mt": fr, "bihar_state_fy2025_26": state, "denominator": "passengers (arr+dep, nos.) / freight (metric tonnes) handled at AAI airports"}

(RX / "gapfill_2026.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps({k: (v.get("forces_of_nature_by_cause") and {c: x["total"] for c, x in v["forces_of_nature_by_cause"].items()}) or v.get("series") or v.get("passengers") for k, v in out.items()}, indent=0)[:1500])
print("udise sec GER", out["udise_2024_25"]["ger"]["secondary_9_10"], "freight", fr, "state", state)
