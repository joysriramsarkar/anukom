#!/usr/bin/env bash
# Verify the remaining AI-generated CJK->Bengali chunks with the free-tier
# Gemini Decisions keys, then sample the en->bn LaBSE-low tier.
# Safe to re-run: completed chunk files are skipped.
set -euo pipefail
cd "$(dirname "$0")/.."

IN=data/unified/verification_large/cjk_unverified/inputs
CJK_OUT=data/unified/verification_large/cjk_unverified/decisions/prod
EN_OUT=data/unified/verification_large/en-bn/decisions/prod
mkdir -p logs "$CJK_OUT" "$EN_OUT"

common=(
  --api-key-file "" --opencode-key-label "Gemini API key"
  --extra-keys-dir "$HOME/.config/anukom/free_keys" --validate-keys
  --batch-size 100 --chunk-size 500 --workers 11 --tpm 40000
  --price-per-m 0.0 --run-label cjk-free-multikey
)

if pgrep -f "[v]erify_en_bn_decisions.py.*--run-label cjk-free-multikey" >/dev/null; then
  echo "CJK verifier already running; nothing to do"
  exit 0
fi

.venv/bin/python scripts/verify_en_bn_decisions.py \
  --direction ja-bn \
  --input "$IN/ja_bn_arena_merged.jsonl" \
  --input "$IN/ja_bn_batches.jsonl" \
  --output-dir "$CJK_OUT" \
  --progress data/unified/reports/cjk_ja_bn_decisions_progress.json \
  "${common[@]}"

.venv/bin/python scripts/verify_en_bn_decisions.py \
  --direction ko-bn \
  --input "$IN/ko_bn_chunks.jsonl" \
  --output-dir "$CJK_OUT" \
  --progress data/unified/reports/cjk_ko_bn_decisions_progress.json \
  "${common[@]}"

# Informative 20k sample of the low-LaBSE en->bn tier (rest is resumable).
.venv/bin/python scripts/verify_en_bn_decisions.py \
  --direction en-bn \
  --input data/unified/filtered/en-bn/en_bn_labse_low.jsonl \
  --max-rows 20000 \
  --output-dir "$EN_OUT" \
  --progress data/unified/reports/en_bn_low_decisions_sample_progress.json \
  --api-key-file "" --opencode-key-label "Gemini API key" \
  --extra-keys-dir "$HOME/.config/anukom/free_keys" --validate-keys \
  --batch-size 100 --chunk-size 500 --workers 11 --tpm 40000 \
  --price-per-m 0.0 --run-label low-sample-free

echo "ALL DONE"
