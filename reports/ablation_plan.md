# Ablation — clean রানের উন্নতির কারণ খোঁজা

**তারিখ:** ১৬ ডিসেম্বর ২০২৬ · **অবস্থা:** লোকাল GPU (RTX 2050) কিউ RUNNING (bf16 সংশোধনের পর পুনঃচালু)

> **সংশোধনী (১৬ ডিসেম্বর, পরে):** প্রথম fp16 কিউ (A/B/C) **অবৈধ** ছিল — লোকাল torch 2.6 + RTX 2050-এ T5 fp16 autocast-এ GradScaler প্রতিটি step skip করেছে (লগে loss 0.0, grad_norm NaN, LR 0.0; তিন রানের prediction md5 হুবহু এক, degenerate আউটপুট)। E শুরু হওয়ার পরপরই ধরা পড়ায় বন্ধ করে দেওয়া হয়। bf16 diagnostic-এ (শুধু precision বদলে) loss 19.07→16.75 (50 step), grad finite — তাই কিউ bf16-এ পুনঃচালু; ভাঙা লগ `*_broken_fp16.log` হিসেবে রাখা, অ্যাডাপ্টার মুছে ফেলা। Kaggle T4-এর fp16 clean রান প্রভাবিত নয় (লস 152→24, আসল অ্যাডাপ্টার যাচাইকৃত)।

## প্রশ্ন

clean-mix রানে chrF++ প্রায় দ্বিগুণ (en 22.58 বনাম v2-এর 12.64) — কারণ কোনটি?

1. **ডেটা:** clean mix (১৭১,০৮১; decontam + মান-ফিল্টার) বনাম balanced mix (৮,৯১,৮৯৩)
2. **LR:** arg 1.5e-4 (effective 3e-4, α/r=2) বনাম arg 5e-5 (effective 1e-4; v1–v3-এর সেটিং)
3. **Steps:** ৫,২০০ বনাম ১,৮০০–৩,২০০ (v1→v2-তে +১,২০০ step-এ মাত্র +০.৪ এসেছিল)

আগের টিনি LR sweep (`reports/_local_gpu_tests.json`, ১০০ বাক্য/২৫০ step): LR 3e-5→held chrF 0.0, 1e-4→1.23, **3e-4→12.56** — LR-ই প্রধান সন্দেহভাজন।

## ডিজাইন (kernel-clean রেসিপি হুবহু, একবারে একটি ফ্যাক্টর)

লোকাল স্ক্রিপ্ট `ablation_train.py` = `kaggle/kernel-clean/train.py`-এর প্যাচড কপি (পাথ/LR/steps env-নিয়ন্ত্রিত; LoRA r32 α64, cosine, wd 0.01, batch 8×accum2, max_len 256, seed 42)। Smoke: batch 8 RTX 2050 (4 GB)-এ ফিট করেছে, **3.64 s/step**; ১০০০-step রান ≈১ ঘণ্টা + eval।

| রান | ডেটা | LR (arg) | Steps | উদ্দেশ্য |
|---|---|---:|---:|---|
| A | clean | 1.5e-4 | 1000 | বেসলাইন (রেসিপি @1000) |
| B | clean | 5e-5 | 1000 | LR ablation (A−B = LR অবদান) |
| C | balanced | 1.5e-4 | 1000 | Data ablation (A−C = clean ডেটার অবদান) |
| E | release-clean (১৫৪,২৯৩) | 1.5e-4 | 5200 | একই রেসিপিতে release-tier রান |

Steps-এর অবদান: A (1000) বনাম Kaggle clean (5200, একই ডেটা/LR) তুলনা থেকে। প্রতিটি রানের built-in final eval-এ FLORES chrF++/BLEU; পরে COMET (GPU) সব অ্যাডাপ্টারে।

## প্রাথমিক ফল (১৬ ডিসেম্বর, bf16)

| রান | ডেটা | LR | Steps | en | zh | ja | ko |
|---|---|---:|---:|---:|---:|---:|---:|
| A | clean | 1.5e-4 | 1000 | **14.10** | **14.46** | **14.29** | **14.23** |
| B | clean | 5e-5 | 1000 | 8.63 | 8.83 | 8.82 | 9.43 |
| C | balanced | 1.5e-4 | 1000 | 11.96 | 11.61 | 11.53 | 11.82 |
| clean-5200 | clean | 1.5e-4 | 5200 | 22.58 | 18.74 | 19.45 | 18.53 |
| E | release-clean | 1.5e-4 | 5200 | (চলছে; ~৪৫%) | | | |

ভাষা-গড় (৪ ভাষা): A **14.27**, B **8.93**, C **11.73**, clean-5200 **19.83**।

**তিন ফ্যাক্টরের অবদান (১০০০ step-এ একবারে একটি):**
- **LR (A−B): +৫.৩৪** — 1.5e-4 বনাম 5e-5; loss শেষে A 3.74 বনাম B 4.29। সবচেয়ে বড় একক ফ্যাক্টর।
- **ক্লিন ডেটা (A−C): +২.৫৪** — clean বনাম balanced মিক্স, একই LR/স্টেপ/রেসিপি; loss A 3.74 বনাম C 3.90। মাপা যায়, তবে LR-এর অর্ধেকেরও কম।
- **Steps (clean-5200 − A): +৫.৫৬** — একই ডেটা/LR, ১০০০ → ৫২০০ step।

অর্থাৎ ক্লিন রানের উন্নতি মূলত LR + বেশি steps-এর যুগ্ম ফল; ডেটা-পরিচ্ছন্নতা ~২.৫ পয়েন্টের ছোট কিন্তু বাস্তব অবদান। E-র (release-tier @ 5200) ফল শেষ হলে release বনাম research মিক্সের পার্থক্যও জানা যাবে (উল্লেখ্য, E-তে eval ফাইল `flores_{lang}_200.jsonl` release-clean ডেটাসেটে নেই — eval-epoch `ANUKOM_EVAL_DIR` দিয়ে clean eval ফোল্ডার দেওয়া হয়েছে, একই FLORES ২০০ সেট)।

**পরিচালনা-নোট:** ৭ GB RAM-এ COMET (CPU) আর ট্রেনিং একসাথে চালালে OOM — C ও COMET দুটোই প্রথমে মারা গিয়েছিল। এখন শুধু ট্রেনিং চলছে; COMET ট্রেনিং শেষে আলাদা ব্যাচে।

## আর্টিফ্যাক্ট ও AWS নোট

- লগ/মেট্রিকস: `checkpoints/ablation/<run>.log`, অ্যাডাপ্টার `checkpoints/ablation/<run>/adapter`, `metrics.json` ও `predictions.jsonl` একই ডিরে।
- AWS: ১৬ ডিসেম্বর যাচাই — সেশন এক্সপায়ার্ড (`aws login` দরকার), তাই কোটা আজ যাচাই করা যায়নি। শেষ যাচাইকৃত (১৫ ডিসেম্বর): G-instance on-demand কোটা 0, বৃদ্ধির অনুরোধ (8 vCPU, `68c5fd0b…`) CASE_OPENED। লঞ্চ স্ক্রিপ্ট `scripts/aws_train/` প্রস্তুত আছে।
