# BN–JA Corpus Training (mT5 LoRA, local GPU) — ১৪ ডিসেম্বর ২০২৬

> **নোট (১৫ ডিসেম্বর ২০২৬):** নিচের 335-বাক্যের held-out সেটটি ১৫ ডিসেম্বরের split-rebuild-এর আগের পুরনো স্প্লিট — নতুন স্প্লিটে (`data/interim/bnja_heldout_sentences.jsonl`, ৫১১ বাক্য) এই স্কোর সরাসরি তুলনীয় নয়। একই 335-বাক্যের প্রেডিকশনে COMET = **0.5668** (chrF++ 17.08); বিস্তারিত [`reports/comet_baseline.md`](comet_baseline.md)।

## নতুন ডেটা মার্জ

`bn_ja_pairs_1001_1300.json` (300 জোড়া, id 1001–1300; ক্যাটাগরি:
হোয়াটসঅ্যাপ/ফেসবুক/টেলিগ্রাম/ইউটিউব/সামাজিক মাধ্যম/প্রযুক্তি ×50)
মূল ফাইলে যুক্ত করা হয়েছে (`scripts/merge_bn_ja_new.py`):

- নতুন একীভূত ক্যাটাগরি **সামাজিক মাধ্যম ও প্রযুক্তি** (+300, শেষে append —
  আগের 1,182 রেকর্ডের id অপরিবর্তিত, নতুন id 1183–1482)
- মোট **1,482 জোড়া** (unique_bn = unique_ja = 1,482; overlap 0 যাচাইসহ)
- Kaggle backup dataset-এ version 2 আপলোড করে download-back hash মিলানো
  হয়েছে (sha256 1b4af884…)

## ট্রেনিং

- ডেটা: মূল ফাইল বাক্য-ভাগ করে paragraph-level split (seed 42):
  train 1,333 অনুচ্ছেদ → **2,920 বাক্য**, held-out 149 অনুচ্ছেদ → **335 বাক্য**
  (`scripts/prepare_bn_ja_sentences.py`; aligned-নয় এমন বাক্য বাদ)
- মডেল: `google/mt5-base` + LoRA (r32, α64, dropout 0.05),
  `train/train_seq2seq.py`, prompt `translate Japanese to Bengali: …`
- কনফিগ: batch 16, lr 1e-4 (arg; কার্যকর α/r=2 → 2e-4), 2 epoch
  (366 step), max_len 160, bf16 + gradient checkpointing, label_smoothing 0,
  eval/save প্রতি 100 step, load-best (held-out eval_loss)
- হার্ডওয়ার: লোকাল RTX 2050 (4 GB), ~53 মিনিট (thermal throttle-এ ধীর)
- Loss: train ~18 (শুরু) → ~3.4 (শেষ); held-out eval_loss এপোচ অনুযায়ী
  ~2.65 → **2.43** (best, step 300 — সেই checkpoint-ই সেভ হয়েছে)

## ফলাফল (generation, beam 4)

| সেট | Base chrF++ | Trained chrF++ | Trained BLEU | exact |
|---|---|---|---|---|
| held-out 335 বাক্য | 0.03 | **17.08** | 1.72 | 0 |
| train নমুনা 200 | 0.03 | 16.41 | 1.42 | 0 |

নমুনা: apologetic "দৈনন্দে দুটি ঘরের মধ্যে একটি দরজা তৈরি করে"
(ref-এর মূলভাব ঠিক), আবার কোথাও গার্বল ("পরিবর্তন করতে দিন দেখে
দেখাবেন") ও পুনরাবৃত্তি। Held-out ≈ train স্কোর — মুখস্থ নয়, সাধারণীকরণ।

## সিদ্ধান্ত

- 2,920 বাক্যে 2 epoch-এ **0 → 17 chrF** (held-out) — পাইপলাইন শেখে ও
  সাধারণীকরণ করে (Gate-1-এর সাথে সামঞ্জস্যপূর্ণ)।
- FLORES ja zero-shot NLLB baseline 34.89-এর সাথে তুলনা করা যাবে না
  (ভিন্ন test set — নিজের held-out বাক্য তুলনামূলক সহজ/একই স্টাইল)।
- পরের ধাপের বিকল্প: এই corpus-কে বৃহৎ মিক্সে anneal হিসেবে upweight,
  অথবা Kaggle T4-তে একই কনফিগ দ্রুত পুনরাবৃত্তি + FLORES-এ মূল্যায়ন।
