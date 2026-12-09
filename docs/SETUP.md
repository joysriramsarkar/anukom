# Anukom — Setup

## পরিবেশ

| উপাদান | মান |
|---|---|
| OS | WSL2 Debian |
| Project | `/home/joy/projects/onucom` |
| Python | 3.11.18 (`uv` managed) |
| venv | `.venv/` |
| Disk | 1 TB ext4, ~839 GB free |
| RAM | 7.7 GB |
| CPU | 16 threads |
| GPU | RTX 2050 4 GB (data prep only; training on cloud GPU) |
| PyTorch | CPU wheel (`2.15.0+cpu`) |

## চালু করা

```bash
cd ~/projects/onucom
source .venv/bin/activate
python --version
```

## Hugging Face লগইন (gated ডেটার জন্য)

FLORES+, IN22 ও BPCC gated। একবার লগইন করুন:

```bash
cd ~/projects/onucom
source .venv/bin/activate
hf auth login
# টোকেন পেস্ট করুন (https://huggingface.co/settings/tokens)
python scripts/check_hf.py
```

টোকেন চ্যাটে না দিয়ে শুধু লোকাল মেশিনে রাখাই নিরাপদ।

## ডেটা

```bash
python scripts/catalog.py                  # সারসংক্ষেপ
python scripts/catalog.py --markdown       # পূর্ণ তালিকা
python scripts/download_opus.py --priority P0 --keep-zip
python scripts/download_hf.py --repo ai4bharat/samanantar --patterns 'bn/*.parquet' --out data/raw/samanantar
python scripts/prepare_opus.py
python scripts/prepare_hf_parquet.py --glob 'data/raw/samanantar/bn/*.parquet' --out data/interim/samanantar_bn.jsonl --src-col src --tgt-col tgt --license CC-BY-NC-4.0 --license-tier nc --provenance samanantar --max-pairs 1500000
```

## পরীক্ষা

```bash
PYTHONPATH=src .venv/bin/python -m pytest -q
```

## নোট

- `.venv`, `data/`, `checkpoints/`, `logs/` git-এ নেই।
- সব ডেটাসেটের উৎস/লাইসেন্স: `data/manifests/sources.yaml`।
- লাইসেন্স-টিয়ার: `open / attribution / sharealike / nc / unknown`।
