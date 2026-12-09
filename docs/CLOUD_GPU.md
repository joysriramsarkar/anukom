# Anukom — Cloud GPU plan

লোকাল RTX 2050 (4 GB) শুধু ডেটা-প্রস্তুতি ও smoke-test-এর জন্য। আসল ট্রেনিং ক্লাউডে।

## ১. কোন কাজে কী GPU

| কাজ | ন্যূনতম | আরামদায়ক | আনুমানিক সময় |
|---|---|---|---|
| MADLAD-3B teacher QLoRA | 1× RTX 4090 24GB (4-bit) | 1× A100 40/80GB | 2–6 ঘণ্টা/রাউন্ড |
| Teacher synthetic inference (1–2M) | 1× A100 80GB | 2× A100 80GB | 8–20 ঘণ্টা |
| mT5-580M student SFT (LoRA) | 1× RTX 4090 24GB | 1× A100 40GB | 3–10 ঘণ্টা/রাউন্ড |
| mT5-580M full FT | 1× A100 40GB | 1× A100 80GB | 6–15 ঘণ্টা |
| 200M distillation | 1× RTX 4090 | 1× A100 40GB | 3–8 ঘণ্টা |
| DPO/CPO | 1× RTX 4090 | 1× A100 40GB | 1–3 ঘণ্টা |

## ২. প্রদানকারী

- **RunPod** — সহজ, A100/4090, persistent volume।
- **Vast.ai** — সস্তা, কিন্তু ইনস্ট্যান্সস্থিতিশীলতা কম।
- **Lambda Labs** — ভালো A100, কম availability।
- **Kaggle/Colab** — শুধু ছোট smoke-test; বড় রাউন্ড নয়।

**বাজেট:** $১০০–৩০০ (মাস্টারপ্ল্যান §৯)। প্রথম রাউন্ডে ২০–৪০ GPU-ঘণ্টা যথেষ্ট।

## ৩. ইনস্ট্যান্স সেটআপ

```bash
# Ubuntu + CUDA 12.4 image
sudo apt update && sudo apt install -y git curl unzip
curl -LsSf https://astral.sh/uv/install.sh | sh
cd ~
git clone <your-repo> anukom   # অথবা rsync/scp
cd anukom
uv venv --python 3.11 .venv
source .venv/bin/activate

# CUDA torch
uv pip install torch --index-url https://download.pytorch.org/whl/cu124
uv pip install -r requirements-core.txt
uv pip install -r requirements-gpu.txt
```

> `deepspeed`/`flash-attn` ঐচ্ছিক; না লাগলে বাদ দিন। QLoRA-র জন্য `bitsandbytes` বাধ্যতামূলক।

## ৪. ডেটা স্থানান্তর

- ছোট: `rsync -avz data/processed/ user@host:~/anukom/data/processed/`
- বড়: `rclone` (S3/R2) বা Hugging Face Datasets-এ private repo।
- চেকপয়েন্ট: training শেষে `rclone copy` করে লোকাল/SSD-তে নামান।

## ৫. প্রথম রাউন্ডের অর্ডার

1. `research_v0` দিয়ে mT5-580M LoRA SFT (baseline-এর সাথে তুলনা)।
2. MADLAD teacher QLoRA (gold + clean parallel)।
3. Teacher দিয়ে ১–২M synthetic (CJK বিশেষভাবে)।
4. Student distillation/SFT (teacher + human gold)।
5. FLORES+/IN22-এ মূল্যায়ন; গেট পাস হলে style SFT/DPO।

## ৬. সতর্কতা

- প্রতি রানে config + git SHA + ডেটা hash লগ করুন।
- `save_total_limit` ছোট রাখুন; চেকপয়েন্ট বড়।
- ইনস্ট্যান্স বন্ধ করার আগে `reports/` ও `checkpoints/` ব্যাকআপ।
- লাইসেন্স-টিয়ার মেনে চলুন: `release_v0`-তে NC/unknown নেই।
