#!/usr/bin/env bash
# Run the en->bn Decisions API verification pipeline:
#   1) paid Tier-1 key for the first stage, with a hard USD budget cap;
#   2) free-tier key for the remaining rows (reuses chunks from stage 1).
# Both stages reuse legacy Gemma-4-31B verdicts via the binary hash index so
# already-verified rows do not consume paid or free quota.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PY="$ROOT/.venv/bin/python"
OUT="$ROOT/data/unified/verification_large/en-bn/decisions/prod"
LEGACY_INDEX="$ROOT/data/unified/verification_large/en-bn/decisions/legacy_verdict_index.bin"
HIGH="$ROOT/data/unified/filtered/en-bn/en_bn_labse_high.jsonl"
BORDER="$ROOT/data/unified/filtered/en-bn/en_bn_labse_borderline.jsonl"
PAID_CAP_USD="${PAID_CAP_USD:-12.0}"
mkdir -p "$OUT"

echo "chain_start paid_cap_usd=$PAID_CAP_USD at $(date -u +%FT%TZ)" >> "$OUT/chain.log"

"$PY" scripts/verify_en_bn_decisions.py \
  --input "$HIGH" \
  --input "$BORDER" \
  --output-dir "$OUT" \
  --progress "$ROOT/data/unified/reports/en_bn_decisions_paid_progress.json" \
  --legacy-index "$LEGACY_INDEX" \
  --batch-size 100 \
  --chunk-size 500 \
  --workers 8 \
  --tpm 2500000 \
  --price-per-m 0.10 \
  --budget-usd "$PAID_CAP_USD" \
  --run-label paid-tier1 \
  > "$OUT/paid_run.log" 2>&1
PAID_RC=$?
echo "paid_exit=$PAID_RC at $(date -u +%FT%TZ)" >> "$OUT/chain.log"

"$PY" scripts/verify_en_bn_decisions.py \
  --input "$HIGH" \
  --input "$BORDER" \
  --output-dir "$OUT" \
  --progress "$ROOT/data/unified/reports/en_bn_decisions_free_progress.json" \
  --legacy-index "$LEGACY_INDEX" \
  --api-key-file "" \
  --opencode-key-label "Gemini API key" \
  --batch-size 100 \
  --chunk-size 500 \
  --workers 4 \
  --tpm 40000 \
  --price-per-m 0.0 \
  --run-label free-tier \
  > "$OUT/free_run.log" 2>&1
FREE_RC=$?
echo "free_exit=$FREE_RC at $(date -u +%FT%TZ)" >> "$OUT/chain.log"
echo "chain_done at $(date -u +%FT%TZ)" >> "$OUT/chain.log"
