#!/usr/bin/env bash
# Run after `hf auth login` and accepting the dataset terms in the browser.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== checking access =="
.venv/bin/python scripts/check_hf.py

echo "== downloading FLORES+ / IN22 =="
.venv/bin/python scripts/download_eval.py

echo "== building aligned eval JSONL =="
.venv/bin/python scripts/make_eval_set.py

echo "DONE"
