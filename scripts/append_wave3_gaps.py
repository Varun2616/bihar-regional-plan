#!/usr/bin/env python3
"""Append Wave-3 strategy/connectivity data gaps as section 10 of reports/data_gaps_audit.md (idempotent)."""
import json, pathlib
R = pathlib.Path(__file__).resolve().parent.parent / "reports"; md = R / "data_gaps_audit.md"
txt = md.read_text().split("\n## 10. Wave-3 strategy & connectivity gaps")[0].rstrip() + "\n"
rows = []
for g in json.loads((R / "strategy_north_bihar.json").read_text())["data_gaps"]:
    rows.append(("north-bihar-strategist", g.get("metric"), g.get("intended_granularity", ""), g.get("recommended_source", g.get("reason", ""))))
sg = json.loads((R / "strategy_south_central_bihar.json").read_text())["data_gaps"]
for k, v in sg.items():
    if isinstance(v, dict):
        for m, x in v.items():
            rows.append(("south-central-bihar-strategist", m, f"district ({x.get('count', '')} in scope)" if isinstance(x, dict) else "", x.get("status", "") if isinstance(x, dict) else str(x)[:120]))
    elif isinstance(v, list):
        for x in v: rows.append(("south-central-bihar-strategist", x.get("metric", str(x))[:120] if isinstance(x, dict) else str(x)[:120], "", (x.get("recommended_source", "") if isinstance(x, dict) else "")))
for g in json.loads((R / "connectivity_aviation_waterways.json").read_text())["gaps"]:
    rows.append(("connectivity-transit-architect", g.get("metric"), g.get("status", ""), g.get("why_missing", "")))
esc = lambda s: str(s or "").replace("|", "/").replace("\n", " ")
out = txt + "\n## 10. Wave-3 strategy & connectivity gaps\n\nGaps surfaced while building the strategies. Proposals touching these are labelled `commission_proposal` / `design_proposal`.\n\n| Agent | Metric | Granularity / status | Reason / recommended source |\n|---|---|---|---|\n"
out += "\n".join(f"| {esc(a)} | {esc(b)} | {esc(c)} | {esc(d)[:220]} |" for a, b, c, d in rows) + "\n"
md.write_text(out); print(len(rows), "rows appended")
