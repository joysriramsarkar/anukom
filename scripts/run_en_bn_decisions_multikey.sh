#!/usr/bin/env bash
# Resume the en→bn Decisions verification with all free-tier keys.
# Safe to re-run: completed chunk files are skipped, only missing chunks are sent.
set -euo pipefail
cd "$(dirname "$0")/.."

if pgrep -f "[v]erify_en_bn_decisions.py.*--run-label free-multikey" >/dev/null; then
  echo "verifier already running; nothing to do"
  exit 0
fi

exec .venv/bin/python scripts/verify_en_bn_decisions.py \
  --input data/unified/filtered/en-bn/en_bn_labse_high.jsonl \
  --input data/unified/filtered/en-bn/en_bn_labse_borderline.jsonl \
  --output-dir data/unified/verification_large/en-bn/decisions/prod \
  --progress data/unified/reports/en_bn_decisions_multikey_progress.json \
  --legacy-index data/unified/verification_large/en-bn/decisions/legacy_verdict_index.bin \
  --api-key-file "" --opencode-key-label "Gemini API key" \
  --extra-keys-dir "$HOME/.config/anukom/free_keys" --validate-keys \
  --batch-size 100 --chunk-size 500 --workers 11 --tpm 40000 \
  --price-per-m 0.0 --run-label free-multikey
