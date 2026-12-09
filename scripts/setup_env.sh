#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

echo "[1/3] torch (CPU wheel)"
uv pip install --python .venv/bin/python torch --index-url https://download.pytorch.org/whl/cpu

echo "[2/3] core packages"
uv pip install --python .venv/bin/python -r requirements-core.txt

echo "[3/3] dev tools"
uv pip install --python .venv/bin/python pytest ruff ipython

echo "ENV_OK"
