# Anukom — COMET মূল্যায়ন: ১০০k-resume ও ৫০০k রান + NLLB তুলনা

**তারিখ:** ২২ ডিসেম্বর ২০২৬ · **মেট্রিক:** COMET `Unbabel/wmt22-comet-da` (COMET 2.2.7) · **সেট:** FLORES+ devtest, প্রতি ভাষায় প্রথম ২০০ id (মোট ৮০০ বাক্য, `kaggle/output-mt5-v2/predictions.jsonl`-এর id-এর সাথে হুবহু মিলিয়ে)
**স্ক্রিপ্ট:** `eval/eval_comet.py` · **প্রেডিকশন:** `reports/preds/mt5_100k_resume_flores200.jsonl`, `reports/preds/mt5_500k_resume_flores200.jsonl` (লোকাল RTX 2050, fp16, batch 16, beam 2) · **ফলাফল:** `reports/comet_100k_500k.json`, `reports/comet_100k_500k_table.json`

## ১. মূল তুলনা (একই ৮০০ বাক্য; COMET / chrF++ / BLEU)

| সিস্টেম | en COMET | zh COMET | ja COMET | ko COMET | ALL (800) COMET | ALL chrF++ | ALL BLEU |
|---|---:|---:|---:|---:|---:|---:|---:|
| **NLLB-200 distilled 600M CT2 INT8, zero-shot** | **0.8620** | **0.8026** | **0.8021** | **0.7887** | **0.8139** | 38.87 | 9.43 |
| mT5-base SFT v2 (১০০k, ৩,১২৫ step) | 0.5695 | 0.5322 | 0.5163 | 0.5326 | 0.5377 | 11.90 | 0.21 |
| mT5-clean (১৭১k, ৫,২০০ step, আগের সেরা) | 0.6659 | 0.6195 | 0.6235 | 0.5980 | 0.6267 | 20.04 | **1.95** |
| **১০০k + ২ epoch resume (৯,৩৭৫ step)** | 0.6555 | 0.6154 | 0.6184 | 0.6086 | 0.6245 | 19.04 | 1.02 |
| **১০০k resume + ৫০০k (১০k step, মোট ১৯,৩৭৫)** | **0.6699** | **0.6381** | **0.6367** | **0.6105** | **0.6388** | **20.52** | 1.85 |

চরম তুলনা (NLLB − সেরা mT5 ৫০০k):

| ভাষা | NLLB COMET | ৫০০k COMET | ব্যবধান |
|---|---:|---:|---:|
| en | 0.8620 | 0.6699 | **−0.1921** |
| zh | 0.8026 | 0.6381 | **−0.1645** |
| ja | 0.8021 | 0.6367 | **−0.1654** |
| ko | 0.7887 | 0.6105 | **−0.1782** |
| ALL | 0.8139 | 0.6388 | **−0.1751** |

## ২. কী শিখলাম

1. **ধারাবাহিক উন্নতি COMET-এও প্রতিফলিত:** SFT v2 → ১০০k-resume → ৫০০k-এ COMET ALL ক্রমে **0.5377 → 0.6245 → 0.6388** (+০.১০১)। chrF++ ১১.৯০ → ১৯.০৪ → ২০.৫২ (+৮.৬২) — অর্থাৎ অগ্রগতি শুধু পৃষ্ঠতল নয়, আংশিকভাবে অর্থও ভালো হচ্ছে।
2. **৫০০k রান mT5-clean-কে COMET ও chrF++ উভয়ই ছাড়িয়ে গেছে:** COMET ALL ০.৬৩৮৮ বনাম ০.৬২৬৭ (+০.০১২১), প্রতি ভাষাতেই এগিয়ে (en +০.০০৪, zh +০.০১৯, ja +০.০১৩, ko +০.০১৩); chrF++ ২০.৫২ বনাম ২০.০৪ (+০.৪৮)। BLEU-এ ১.৮৫ বনাম ১.৯৫ সামান্য পিছিয়ে।
3. **কিন্তু NLLB-এর সাথে ব্যবধান এখনো বিশাল:** সেরা মডেলও ALL COMET-এ **০.১৭৫** (১৭.৫ পয়েন্ট) পিছিয়ে; en-এ ০.১৯২। রিলিজ গেট (en ≥ 0.86–0.872, CJK ≥ 0.80) থেকে অনেক দূরে।
4. **খরচ-লাভের হিসাব:** ১০০k-resume → ৫০০k (অতিরিক্ত ১০k step) COMET +০.০১৪৩, chrF++ +১.৫ পয়েন্ট (NFC, ২০০-উপসেট)। COMET-এর দিক থেকে লাভ কমতে শুরু করেছে — পরের বড় লাফের জন্য দরকার (ক) বেশি ও পরিচ্ছন্ন ডেটা, (খ) MADLAD শিক্ষক-সিন্থেটিক ডেটা, (গ) সম্ভবত বড় মডেল/NLLB-ধাঁচের স্টুডেন্ট।

## ৩. পুনরুৎপাদন

```bash
# নতুন অ্যাডাপ্টারের প্রেডিকশন (২০০/ভাষা)
.venv/bin/python scripts/gen_preds_new_adapters.py \
  --adapter kaggle/output-sft-500k-resume \
  --out reports/preds/mt5_500k_resume_flores200.jsonl --n 200 --batch 16 --beams 2

# COMET (একই id-উপসেটে সব সিস্টেম)
.venv/bin/python eval/eval_comet.py --out reports/comet_100k_500k.json \
  --ids-from kaggle/output-mt5-v2/predictions.jsonl --batch 8 --device auto \
  --set "nllb=reports/preds/nllb_ct2_flores_800.jsonl:pred" \
  --set "mt5clean=kaggle/output-mt5-clean/predictions.jsonl:pred" \
  --set "mt5v2=kaggle/output-mt5-v2/predictions.jsonl:pred" \
  --set "mt5_100k_resume=reports/preds/mt5_100k_resume_flores200.jsonl:pred" \
  --set "mt5_500k_resume=reports/preds/mt5_500k_resume_flores200.jsonl:pred"

# chrF++/BLEU JOIN টেবিল
reports/comet_100k_500k_table.json (উপরের স্ক্রিপ্ট থেকে তৈরি)
```

**নোট:** COMET স্কোর উপরের ২০০/ভাষা উপসেটে; পূর্ণ ১,০১২-বাক্য সেটে মডেলের chrF++ (রিপোর্টের মূল টেবিল) en ২০.৯৬ / zh ১৮.৭২ / ja ১৮.৪২ / ko ১৮.২৯। NLLB-এর en পূর্ণ ১,০১২-এ COMET ০.৮৫৪৬ (২০০-উপসেটে ০.৮৬২০)। **NFC সংশোধন:** এই টেবিলের প্রেডিকশনগুলো NFC (প্রিকম্পোজড ড়/ঢ়/য়) করতে chrF++/BLEU সামান্য বেড়েছে (১০০k-resume ১৮.২৪→১৯.০৪, ৫০০k-resume ১৯.৬৬→২০.৫২); COMET অপরিবর্তিত।

**পরবর্তী রান:** ৫০০k-resume থেকে আরও ৪,০০০ step (মোট ২৩,৩৭৫) নিয়ে run2-এর ফলাফল: `reports/comet_500k_run2_4000.md` — ALL COMET **0.6420**, chrF++ **21.27**, BLEU **2.21**।
