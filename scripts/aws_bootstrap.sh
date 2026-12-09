#!/usr/bin/env bash
# Bootstrap an AWS GPU instance for Anukom.
# Run after the repo has been copied to ~/anukom (rsync or S3 sync).
set -euo pipefail

sudo apt-get update
sudo apt-get install -y git curl unzip build-essential

if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="$HOME/.local/bin:$PATH"

cd "$HOME/anukom"
uv venv --python 3.11 .venv
# shellcheck disable=SC1091
source .venv/bin/activate

uv pip install torch --index-url https://download.pytorch.org/whl/cu124
uv pip install -r requirements-core.txt
uv pip install -r requirements-gpu.txt

echo "== GPU =="
nvidia-smi
echo "== Python =="
python - <<'PY'
import torch
print("torch", torch.__version__, "cuda", torch.cuda.is_available())
if torch.cuda.is_available():
    print("device", torch.cuda.get_device_name(0))
    print("vram_gb", round(torch.cuda.get_device_properties(0).total_memory / 1e9, 1))
PY
echo "BOOTSTRAP_OK"
