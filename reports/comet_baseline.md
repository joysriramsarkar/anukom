# Anukom — COMET বেসলাইন v0 (`wmt22-comet-da`)

**তারিখ:** ১৫ ডিসেম্বর ২০২৬ · **মেট্রিক:** COMET `Unbabel/wmt22-comet-da` (COMET 2.2.7, RF-ভিত্তিক, স্কোর ০–১) · **হার্ডওয়্যার:** RTX 2050 ৪ GB, fp32, batch 32
**স্ক্রিপ্ট:** `eval/eval_comet.py` (লোকাল HF ক্যাশ থেকে অফলাইনে চলে) · **ফলাফল JSON:** `reports/comet_flores_200.json`, `reports/comet_flores_en_full.json`, `reports/comet_en100_ablations.json`, `reports/comet_bnja.json`

এতদিন সব রিপোর্টে শুধু chrF++/BLEU ছিল — প্রাইমারি রিলিজ-গেট **COMET কখনো মাপা হয়নি**। এই রিপোর্টে বিদ্যমান সব prediction ফাইল থেকে COMET বেসলাইন স্থাপন করা হলো; কোনো নতুন মডেল চালানো হয়নি।

## ১. FLORES+ devtest — মূল তুলনা (একই ২০০ id/ভাষা)

mT5 রানগুলো `flores-devtest-{lang}-0..199` (৮০০ বাক্য) ব্যবহার করে; NLLB-ও ঠিক একই ২০০ id-তে সীমাবদ্ধ করে তুলনা করা হয়েছে। `ALL` = ৮০০ বাক্যের পুলড স্কোর।

| সিস্টেম | en | zh | ja | ko | ALL (800) |
|---|---:|---:|---:|---:|---:|
| **NLLB-200 distilled 600M, CT2 INT8, zero-shot** (baseline) | **0.8620** | **0.8026** | **0.8021** | **0.7887** | **0.8139** |
| mT5-base SFT v1 (2000 step, 64k) | 0.5598 | 0.5287 | 0.5015 | 0.5179 | 0.5270 |
| mT5-base SFT v2 (3200 step, 102k) | **0.5695** | **0.5322** | 0.5163 | **0.5326** | **0.5377** |
| mT5-base SFT v3 balanced (1800 step, 57.6k) | 0.5286 | 0.5086 | **0.4930** | 0.5104 | 0.5102 |

NLLB en-এর পূর্ণ ১,০১২-বাক্য সেটে COMET = **0.8546** (২০০-উপসেটে 0.8620; সাবসেট সামান্য সহজ, ~0.007 পার্থক্য — আপেক্ষিক তুলনায়的重大 নয়)।

### গেটের সাথে ব্যবধান

মাস্টারপ্ল্যান-এর গেট (COMET ০–১ স্কেলে, §মূল্যায়ন/গেট):

| গেট | শর্ত | NLLB baseline | সেরা mT5 (v2) | ব্যবধান (NLLB − mT5 v2) |
|---|---|---|---|---:|
| G2 EN MVP | EN COMET ≥ baseline + 1 (= **0.872**), chrF++ ≥55 | 0.8620 ✗ (−0.010) | 0.5695 ✗ | **−0.2925** |
| G3 4-language | প্রতি CJK COMET ≥ 0.80 | zh 0.8026 ✓ · ja 0.8021 ✓ · ko 0.7887 ✗ | সব ~0.52–0.53 ✗ | zh −0.2704 · ja −0.2858 · ko −0.2561 |
| G5 Release | EN COMET ≥0.86; CJK ≥0.80; chrF++ ≥58/50 | en 0.8620 ✓ · zh 0.8026 ✓ · ja 0.8021 ✓ · ko 0.7887 ✗ (chrF++ 45.85 en ✗) | সব ✗ | en −0.2925 |

- NLLB নিজেই COMET-এ রিলিজத் গেটের কাছাকাছি (en/zh/ja পাস, ko ০.০১১ কম), যদিও chrF++-এ পিছিয়ে (en 45.85 বনাম ৫৮) এবং লাইসেন্স CC-BY-NC — রিলিজযোগ্য নয়।
- Apache mT5 v2 প্রতিটি ভাষায় **~০.২৬–০.২৯ COMET (২৬–২৯ পয়েন্ট) পিছিয়ে**, chrF++-এও ~৩৩ পয়েন্ট পিছিয়ে। COMET-এর এই ব্যবধান chrF++-এর গল্পকেই নিশ্চিত করে: মডেল বাংলা পৃষ্ঠতল তৈরি শিখেছে, অর্থ/বাক্য-গঠন শেখেনি (length ratio ~০.৪৭, টেমপ্লেট হ্যালুসিনেশন)।
- v3 "balanced" COMET-এও v2-এর চেয়ে সামান্য খারাপ — v3 মাত্র ০.০৬ epoch দেখেছিল, তাই ডেটা-ব্যালান্সের পরীক্ষা এখনো বৈধ নয়।

## ২. NLLB LoRA ablation (FLORES devtest en, প্রথম ১০০ id)

| সিস্টেম | COMET | chrF++ (রিপোর্ট) |
|---|---:|---:|
| NLLB zero-shot (CT2 INT8) | 0.8587 | 47.03 |
| + LoRA v2 (α/r=1, lr 5e-6, 300 step) | **0.8592** (+0.0005) | 46.62 |
| + LoRA v1 (α/r=2, lr 2e-5, 1500 step) | 0.8061 (−0.0526) | 42.70 |

chrF++-এর রায় COMET-এও সমর্থিত: v2 কার্যত zero-shot-এর সমান (পার্থক্য ০.০০০৫ — noise), v1 স্পষ্ট ক্ষতিকর।

> **ডেটা-এরর নোট:** `reports/nllb_v2_local_eval_en100.jsonl`-এর `pred` কলামে ভাঙা Kaggle generation-এর repetition আউটপুট আছে (৬৮/১০০ সাজানো-পুনরাবৃত্তি; COMET দিলে ০.১৬০০), আর `reports/nllb_local_eval_en100.jsonl`-এর `pred` কলামে ৪৫/১০০ ফাঁকা। তাই এখানে বৈধ zero-shot প্রেডিকশন নেওয়া হয়েছে `reports/preds/nllb_ct2_flores_en.jsonl`-এর প্রথম ১০০ বাক্য থেকে (একই id/সোর্স)।

## ৩. বাংলা–জাপানি নিজস্ব কর্পাস (research tier, AI-জেনারেটেড)

| সিস্টেম | সেট | n | COMET |
|---|---|---:|---:|
| NLLB-600M zero-shot (`reports/mvp_ja_goodquality_eval.jsonl`) | পুরনো dev নমুনা | 100 | **0.7945** |
| mT5 LoRA, লোকাল bn–ja SFT (2,744 train বাক্য) | পুরনো held-out | 335 | 0.5668 |

সতর্কতা: (ক) সেট AI-জেনারেটেড ও ছোট, পরম স্কোর নয় — আপেক্ষিক তুলনাই কাজের; (খ) ৩৩৫-বাক্য প্রেডিকশন ১৫ ডিসেম্বরের split-rebuild-এর আগের held-out सेट — নতুন `bnja_heldout_sentences.jsonl`-এর সাথে সরাসরি তুলনীয় নয়; (গ) NLLB-এর ০.৭৯৪৫ পুরনো dev-এর ১০০ বাক্যে। COMET-এও mT5 লোকাল SFT (০.৫৭) NLLB-এর অনেক পিছিয়ে — ১৭ chrF++ হেডলাইন শুধু পৃষ্ঠতল-মিলকে বড় করে দেখায়।

## ৪. পুনরুৎপাদন

```bash
# FLORES ২০০/ভাষা — NLLB + mT5 v1/v2/balanced
python eval/eval_comet.py --out reports/comet_flores_200.json \
  --ids-from kaggle/output-mt5-v2/predictions.jsonl \
  --set "nllb_en=reports/preds/nllb_ct2_flores_en.jsonl:pred" \
  --set "nllb_ja=reports/preds/nllb_ct2_flores_ja.jsonl:pred" \
  --set "nllb_ko=reports/preds/nllb_ct2_flores_ko.jsonl:pred" \
  --set "nllb_zh=reports/preds/nllb_ct2_flores_zh.jsonl:pred" \
  --set "mt5_v1=kaggle/output/predictions.jsonl:pred" \
  --set "mt5_v2=kaggle/output-mt5-v2/predictions.jsonl:pred" \
  --set "mt5_balanced=kaggle/output-mt5-balanced/predictions.jsonl:pred" \
  --set "nllb_800=reports/preds/nllb_ct2_flores_800.jsonl:pred"

# NLLB en পূর্ণ ১০১২
python eval/eval_comet.py --out reports/comet_flores_en_full.json \
  --set "nllb_en_full=reports/preds/nllb_ct2_flores_en.jsonl:pred"

# LoRA ablation (প্রথম ১০০)
python eval/eval_comet.py --out reports/comet_en100_ablations.json --limit 100 \
  --set "nllb_zero=reports/preds/nllb_ct2_flores_en.jsonl:pred" \
  --set "nllb_lora_v2=reports/nllb_v2_local_eval_en100.jsonl:pred_lora_v2" \
  --set "nllb_lora_v1=reports/nllb_local_eval_en100.jsonl:pred_lora"

# bn–ja
python eval/eval_comet.py --out reports/comet_bnja.json \
  --set "mvp_nllb_ja=reports/mvp_ja_goodquality_eval.jsonl:pred" \
  --set "mt5_local_sft_bnja=reports/_bnja_sft_preds.jsonl:pred_trained"
```

`--set LABEL=PATH[:FIELD]` · `--ids-from FILE` (id দিয়ে সীমাবদ্ধ) · `--limit N` · `--batch` · `--device cpu|gpu`।
মডেল লোড হয় `~/.cache/huggingface/hub/models--Unbabel--wmt22-comet-da` থেকে (নেটওয়ার্ক ছাড়া)।

## ৫. সিদ্ধান্ত

1. **COMET বেসলাইন স্থাপিত:** NLLB-600M zero-shot = FLORES+ ৪ ভাষায় **0.8139** (en 0.8620 / zh 0.8026 / ja 0.8021 / ko 0.7887; en-1012 0.8546)।
2. **Apache mT5 ট্র্যাকের প্রকৃত ব্যবধান:** গেটের তুলনায় ~**০.২৬–০.২৯ COMET** পিছিয়ে; এই গেট পূরণে পূর্ণ-epoch পরিচ্ছন্ন ডেটা + MADLAD শিক্ষক-সিন্থেটিক ডেটা + প্রতি রাউন্ডে COMET মনিটরিং ছাড়া উপায় নেই।
3. **NLLB LoRA v2 "ক্ষতি করে না"** — COMET-এও zero-shot-এর সমান (0.8592 বনাম 0.8587)। v1 বাতিল নিশ্চিত (−0.053 COMET)।
4. COMET এখন রিপোর্টিং-এ যুক্ত (`eval/eval_comet.py`); পরের প্রতিটি ট্রেনিং রানের সাথে COMET রিপোর্ট করা উচিত — chrF++ একা মডেলের প্রকৃত অগ্রগতি ~৩০ পয়েন্ট বড় করে দেখায়।
