#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

MODEL=models/nllb-600m-ct2
TOK=models/nllb-600m
OUT=reports/preds

for lang in en zh ja ko; do
  limit=200
  if [ "$lang" = "en" ]; then limit=1012; fi
  echo "=== $lang (limit=$limit)"
  .venv/bin/python eval/eval_ct2.py \
    --model "$MODEL" --tokenizer "$TOK" --family nllb \
    --test "data/eval/flores_${lang}_devtest.jsonl" \
    --limit "$limit" --batch 32 --beams 4 \
    --out "$OUT/nllb_ct2_flores_${lang}.jsonl"
done

echo "BASELINES_DONE"
