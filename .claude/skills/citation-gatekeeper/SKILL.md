---
name: citation-gatekeeper
description: Enforce a strict citation schema on every metric and refuse uncited, interpolated or wrong-denominator values. Use when auditing or merging data JSONs.
---
# Citation Gatekeeper

Every metric object MUST match:
```json
{"value": 0, "unit": "", "year": "", "denominator": "", "source_org": "", "document": "", "url": "", "page": null, "status": "VERIFIED"}
```
- `status` ∈ `VERIFIED` (parsed from a downloaded primary document), `STATE_OR_REGION_ONLY` (published only at state/NSS-region level; `value` holds the state value, `granularity` field mandatory), `GAP` (no official source obtained; `value` = null).
- Reject (strip) any value with empty `url` or non-whitelisted domain.
- NEVER interpolate, impute, average neighbours, or scale a state value down to districts. A district metric that is only state-level → `STATE_OR_REGION_ONLY` at state node, and districts get nothing.
- Denominator checks: unemployment must say its age band (15+, 15-29, 15-59) and status basis (usual status ps+ss / CWS); education attainment cohorts must state age band; MPI must say headcount ratio vs intensity.
- District keys must match `/data/bihar_38_districts.geojson` names 1:1 (38 keys, no extras).
- Every gap goes into `/reports/data_gaps_audit.md` with: metric, intended granularity, what exists, why missing, recommended official source.
