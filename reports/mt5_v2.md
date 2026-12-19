# Anukom mT5-base LoRA — continuation (v2) ফলাফল

**তারিখ:** ১৩ ডিসেম্বর ২০২৬ · **অবস্থা:** COMPLETE · **Kernel:** `joysriramsarkar/anukom-train-v2`

## যা চালানো হয়েছে

- `checkpoint-2000` (SFT v1) থেকে resume → `max_steps=3200` (নতুন 1200 step, ~6.3 ঘণ্টা train + eval)।
- প্রথম চেষ্টায় (`anukom-train-v1` v10) resume ব্যর্থ হয়েছিল: checkpoint dataset-এ ফাইল flat root-এ ছিল, কোড শুধু `checkpoint-*` সাবফোল্ডার খুঁজছিল। `find_resume()` ঠিক করে (flat layout সমর্থন) v2 push করা হয়; log-এ `resuming from …/anukom-ckpt-2000` নিশ্চিত করা হয়েছে।
- মোট দেখা উদাহরণ: 3200 × 32 ≈ 102k (≈100k মিক্সের ~1.02 epoch)।

## ফলাফল (FLORES devtest, ২০০ বাক্য/ভাষা, chrF++)

| ভাষা | v1 (2000 step) | **v2 (3200 step)** | Δ | NLLB zero-shot baseline |
|---|---:|---:|---:|---:|
| en | 12.25 | **12.64** | +0.39 | 45.85 |
| zh | 10.96 | **11.44** | +0.48 | 34.86 |
| ja | 10.61 | **11.15** | +0.54 | 34.89 |
| ko | 11.70 | **11.95** | +0.25 | 35.57 |

BLEU সব ভাষায় ~0.2–0.3 — প্রায় শীঘ্রই শূন্য।

## মূল্যায়ন

- **সব ভাষায় সামান্য উন্নতি**, কিন্তু প্রত্যাশিত 15–20 chrF পৌঁছায়নি।
- ফাঁকা prediction নেই (0/800) — মডেল সাবলীল বাংলা লিখতে শিখেছে, কিন্তু অর্থ ভুল/হ্যালুসিনেশন বেশি ("তিনি বলেন…" টেমপ্লেট)। অর্থাৎ ভাষা শিখেছে, অনুবাদ নয়।
- কারণের কেন্দ্রে ডেটার পরিমাণ: মাত্র ~1 epoch / 102k উদাহরণ mT5-base-এর জন্য যথেষ্ট নয়। আরও step একই ডেটায় চালালে লাভ সীমিত।

## সিদ্ধান্ত

- Apache track-এর পরের ধাপের আগে ডেটা বাড়ানো/teacher-distillation নিয়ে ভাবতে হবে; অন্ধভাবে আরও GPU কোটা পোড়ানো উচিত নয়।
- আউটপুট: `kaggle/output-mt5-v2/` (adapter `anukom-base-v1/`, checkpoint-3200, predictions, log)।
