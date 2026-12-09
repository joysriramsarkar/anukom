# Anukom — $20 AWS spend-limit plan

**বাস্তবতা:** Billing পেজে `Spend limit $20.00`, `Available credits $20.00` দেখাচ্ছে। তাই $200 নয় — **$20 hard cap** ধরে পরিকল্পনা।

## খরচ

`g5.2xlarge` spot (~$0.45–0.70/hr) → **~২৮–৪৪ GPU-ঘণ্টা**।

## প্রথম রাউন্ড (লক্ষ্য: প্রমাণ করা যে fine-tune কাজ করে)

| ধাপ | কাজ | GPU-ঘণ্টা | খরচ |
|---|---|---:|---:|
| 0 | Smoke: 10k জোড়া, ১ স্টেপ, pipeline যাচাই | 0.5 | $0.3 |
| 1 | mT5-580M LoRA SFT: ৩–৫ লাখ balanced, ১ epoch, max_len 256 | 4–6 | $2–4 |
| 2 | FLORES+ ২০০/ভাষা eval | 0.5 | $0.3 |
| 3 | উন্নতি হলে ২য় epoch / ৫ লাখ | 4–6 | $2–4 |
| 4 | (ঐচ্ছিক) MADLAD teacher zero-shot synthetic ১ লাখ | 4–6 | $2–4 |
| 5 | (ঐচ্ছিক) student distillation | 3–5 | $1.5–3 |

**মোট:** ~১২–২৪ GPU-ঘণ্টা, **$৬–১৪** — $20-এর মধ্যে।

## কনফিগ

```bash
python train/train_seq2seq.py \
  --model google/mt5-base --family mt5 \
  --train data/processed/train_v1_balanced.jsonl \
  --dev data/processed/dev_v1_small.jsonl \
  --method lora --lora-r 32 --lora-alpha 64 \
  --epochs 1 --batch 4 --grad-accum 8 --lr 1e-4 \
  --max-length 256 --bf16 --gradient-checkpointing \
  --eval-steps 1000 --out checkpoints/anukom-base-v1
```

- `train_v1_balanced` ৮.৯২ লাখ; প্রথম রাউন্ডে `head -300000` করে ছোট সাবসেট নিন।
- প্রতি ৫০০ স্টেপে checkpoint → S3।
- Spot interruption হলে শেষ checkpoint থেকে resume।

## নিয়ম

- একসাথে একটি ইনস্ট্যান্সের বেশি নয়।
- কাজ না থাকলে **terminate** (stop নয়, EBS খরচ এড়াতে)।
- Billing → Budgets-এ $15 alert।
- প্রথম রাউন্ডের ফলাফল না দেখে teacher/synthetic-এ পুরো বাজেট খরচ নয়।
