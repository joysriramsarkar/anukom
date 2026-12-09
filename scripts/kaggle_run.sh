#!/usr/bin/env bash
# Upload the Kaggle dataset and push the Anukom training kernel.
# Requires ~/.kaggle/kaggle.json from Kaggle → Settings → API.
set -euo pipefail
cd "$(dirname "$0")/.."

KAGGLE=".venv/bin/kaggle"
if [ ! -f "$HOME/.kaggle/kaggle.json" ]; then
  echo "missing ~/.kaggle/kaggle.json — create a token at https://www.kaggle.com/settings/api"
  exit 1
fi

echo "== Kaggle identity =="
$KAGGLE datasets list -m | head -10 || true

echo "== upload data =="
if $KAGGLE datasets list -m | grep -q "anukom-data-v1"; then
  $KAGGLE datasets version -p kaggle/data -m "v1 $(date -u +%Y-%m-%dT%H:%MZ)"
else
  $KAGGLE datasets create -p kaggle/data
fi

echo "== push kernel =="
$KAGGLE kernels push -p kaggle/kernel

echo "== status =="
$KAGGLE kernels status joysriramsarkar/anukom-train-v1

echo
echo "Monitor:  .venv/bin/kaggle kernels status joysriramsarkar/anukom-train-v1"
echo "Output :  .venv/bin/kaggle kernels output joysriramsarkar/anukom-train-v1 -p kaggle/output"
