# Anukom mT5-base LoRA — clean-mix রান ফলাফল (লোকাল মূল্যায়ন)

**তারিখ:** ১৬ ডিসেম্বর ২০২৬ · **অবস্থা:** COMPLETE (Kaggle) + লোকাল eval · **Kernel:** `joysriramsarkar/anukom-train-clean`

## যা চালানো হয়েছে

- ডেটা: research clean mix (`train_v1_clean_mix.jsonl`, **১৭১,০৮১** সারি) — Kaggle ডেটাসেট `joysriramsarkar/anukom-data-clean`
- mT5-base LoRA (r=32, α=64), LR 1.5e-4 (α/r=2 সহ effective 3e-4), batch 8 × grad-accum 2
- **৫,২০০ step** (~০.৯৭ epoch, trainer_state অনুযায়ী), T4, train ~৭.৩ ঘণ্টা; লস ১৫২.৯ → ২৪.১ (একই রানের ভেতরে)

## Kaggle eval ব্যর্থতা ও লোকাল পুনঃমূল্যায়ন

Kaggle রান COMPLETE হলেও `metrics.json` ছিল `{}` এবং `predictions.jsonl` খালি (`DONE … {}`) — কার্নেল `INPUT/eval`-এ eval ফাইল খুঁজে পায়নি, তাই final-eval লুপ কোনো ভাষাই স্কোর করেনি। অ্যাডাপ্টার (`anukom-clean-v1`) ও checkpoint-5200 ঠিকমতো সেভ হয়েছে।

তাই লোকালে একই generation সেটিংসে (prompt `translate {Lang} to Bengali: `, beams=2, `no_repeat_ngram_size=3`, `max_new_tokens=256`) RTX 2050 GPU (fp16) দিয়ে ৮০০ FLORES বাক্যের prediction তৈরি করা হয়; CPU fp32 smoke-এর সঙ্গে ৩০/৩২ prediction হুবহু মিলেছে এবং chrF++ প্রায় সমান (25.23 বনাম 25.31) — অর্থাৎ লোকাল সংখ্যা Kaggle GPU eval-এর সঙ্গে তুলনীয়।

## ফলাফল (FLORES devtest, ২০০ বাক্য/ভাষা)

| ভাষা | v2 chrF++ | v3 balanced chrF++ | **clean chrF++** | **clean BLEU** | **clean COMET** | NLLB zero-shot chrF++ / COMET |
|---|---:|---:|---:|---:|---:|---:|
| en | 12.64 | 11.62 | **22.58** | 3.35 | **0.6659** | 45.85 / 0.8620 |
| zh | 11.44 | 10.98 | **18.74** | 1.53 | **0.6195** | 34.86 / 0.8026 |
| ja | 11.15 | 10.45 | **19.45** | 1.33 | **0.6235** | 34.89 / 0.8021 |
| ko | 11.95 | 11.74 | **18.53** | 1.25 | **0.5980** | 35.57 / 0.7887 |
| ALL | — | — | — | — | **0.6267** | 0.8139 |

COMET তুলনায়: v2 ALL 0.5377 · v3 ALL 0.5102 · **clean ALL 0.6267** (+০.০৮৯ বনাম v2)। খালি prediction: ০/৮০০। নমুনায় বাংলা ফ্লুয়েন্ট, তবে ja/ko-তে অর্থগত ভুল এখনো আছে (যেমন "mice/diabetic" বাক্যে ভুল অনুবাদ)।

## মূল্যায়ন

- **প্লেটো আংশিক ভেঙেছে:** chrF++ আগের সেরা (v2) থেকে প্রায় দ্বিগুণ বেড়েছে সব ভাষায়। সম্ভাব্য তিনটি কারণ একসঙ্গে কাজ করেছে — (১) পরিষ্কার/মানের মিক্স, (২) ৫,২০০ step (~১ epoch; আগের রানে ১,৮০০–৩,২০০), (৩) অনেক বেশি LR (arg 1.5e-4 বনাম 5e-5; effective 3e-4 বনাম 1e-4)। কোনটির কত অবদান ablation ছাড়া বলা যায় না।
- তবু NLLB zero-shot থেকে ব্যবধান বড়ই রয়ে গেছে: chrF++ en-এ ~২৩, CJK-তে ~১৬–১৭ পয়েন্ট; COMET-এ ০.১৯।
- পরের ধাপ: একই রেসিপি release-tier ডেটাসেটে (`anukom-data-release-clean`, ১৫৪,২৯৩ সারি) চালানো এবং distillation (MADLAD সিনথেটিক ৪৪k) মিক্সে যোগ করা; checkpoint-5200 থেকে resume-ও সম্ভব।

## আর্টিফ্যাক্ট

- `kaggle/output-mt5-clean/` — adapter (`anukom-clean-v1`), ckpt/checkpoint-5000 ও -5200, লোকালে তৈরি `predictions.jsonl` + `metrics.json`, Kaggle লগ (gitignored)
- COMET ফল: `reports/comet_results.json` (label `mt5clean`, v2 predictions-এর id-তে সীমাবদ্ধ — আগের বেসলাইনের সঙ্গে একই ৮০০ সেট)
