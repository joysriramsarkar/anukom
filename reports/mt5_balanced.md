# Anukom mT5-base LoRA — balanced-mix রান (v3) ফলাফল

**তারিখ:** ১৫ ডিসেম্বর ২০২৬ · **অবস্থা:** COMPLETE · **Kernel:** `joysriramsarkar/anukom-train-balanced`

## যা চালানো হয়েছে

- ডেটা: `train_v1_balanced` (৮,৯১,৮৯৩ জোড়া; en ৬০০k, ja ১৩৩.৮k, ko ৮০.৮k, zh ৭৭.২k) — Kaggle ডেটাসেট `anukom-data-balanced`
- mT5-base LoRA (r=32, α=64), ব্যাচ ১ × grad-accum ১৬, lr 5e-5 cosine, warmup ২০০
- **১,৮০০ step** (~৫৭.৬k উদাহরণ), T4 ×2, ~১০ ঘণ্টা + eval
- শেষ train loss ~১৩২ (১০০k সেটে ছিল ~১১৭; ভিন্ন ডেটা, তাই সরাসরি তুলনীয় নয়)

## ফলাফল (FLORES devtest, ২০০ বাক্য/ভাষা, chrF++)

| ভাষা | v1 (100k · 2000 step) | v2 (100k · 3200 step) | **v3 (balanced · 1800 step)** | NLLB zero-shot |
|---|---:|---:|---:|---:|
| en | 12.25 | 12.64 | **11.62** | 45.85 |
| zh | 10.96 | 11.44 | **10.98** | 34.86 |
| ja | 10.61 | 11.15 | **10.45** | 34.89 |
| ko | 11.70 | 11.95 | **11.74** | 35.57 |

## মূল্যায়ন

- ব্যালান্সড (বেশি বৈচিত্র্যময়) ডেটা দিলেও **কোনো লাভ হয়নি** — ফল v1-এর সমান, v2/3200-এর চেয়ে সামান্য খারাপ (স্টেপ কম)।
- এটি আবারও নিশ্চিত করে: mT5-base-কে শুধু আরও স্টেপ/একই ধরনের SFT দিয়ে NLLB-এর কাছাকাছি নেওয়া যাবে না। আসল বাধা **ডেটার গুণমান ও পরিমাণ** (teacher-distillation/gold ডেটা), শুধু স্টেপ নয়।
- Apache track এখন থামিয়ে রাখা যায়; পরের অর্থবহ ধাপ হবে MADLAD-3B teacher দিয়ে সিনথেটিক ডেটা + distillation (মাস্টারপ্ল্যানের P2→P3), GPU কোটা (AWS) বা Kaggle কোটা ফিরলে।

## আর্টিফ্যাক্ট

- `kaggle/output-mt5-balanced/` — adapter (`anukom-balanced-v1`), checkpoint, predictions.jsonl, metrics.json, log
