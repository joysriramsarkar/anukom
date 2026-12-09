#!/usr/bin/env bash
# Build the 4-language v1 mixes after the CJK quality filter.
set -euo pipefail
cd "$(dirname "$0")/.."

.venv/bin/python scripts/build_train_mix.py \
  --policy research --out data/processed/research_v1 \
  --exclude "opus_cjk/" --max-per-corpus 2000000

.venv/bin/python scripts/build_train_mix.py \
  --policy release --out data/processed/release_v1 \
  --exclude "opus_cjk/" --max-per-corpus 2000000
