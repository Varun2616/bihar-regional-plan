#!/usr/bin/env bash
# Rebuild Wave-1 JSONs and re-apply the four auditor patches (memory-capped).
set -euo pipefail; cd "$(dirname "$0")/.."
for s in wave1_build wave1_patch_human_capital wave1_patch_health wave1_patch_geo wave1_patch_macro; do
  scripts/safe.sh .venv/bin/python -I scripts/$s.py
done
