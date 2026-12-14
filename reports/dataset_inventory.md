# Dataset Inventory — বর্তমান অবস্থান ও যাচাই মানচিত্র

তৈরি: এই স্ক্রিপ্ট (`scripts/inventory_datasets.py`) চালিয়ে। মোট ফাইল: 3245। লাইন গণনা = newline সংখ্যা (binary দ্রুত গণনা)।

## ১. ডিরেক্টরি সারসংক্ষেপ

| অবস্থান | আকার | ফাইল | মোট লাইন | Git স্ট্যাটাস |
|---|---:|---:|---:|---|
| `data/raw` | 7.0G | 226 | 8,690,463 | ignored (.gitignore: data/raw/) |
| `data/interim` | 13.0G | 2541 | 26,474,793 | ignored (data/interim/) |
| `data/processed` | 7.0G | 17 | 16,020,118 | ignored (data/processed/) |
| `data/eval` | 129.1M | 449 | 151,626 | ignored (data/eval/) |
| `data/good quality` | 1.1M | 1 | 12,045 | **untracked — লোকাল একমাত্র কপি** |
| `data/gold` | 0B | 0 | 0 | ignored; খালি |
| `data/synthetic` | 0B | 0 | 0 | ignored; খালি |
| `data/cards` | 884B | 1 | 14 | 8K — দেখুন নিচে |
| `data/manifests` | 18.0K | 3 | 504 | tracked (exception !data/manifests/*.md|yaml) |
| `kaggle/data` | 53.0M | 7 | 102,753 | local snapshot (Kaggle dataset-এর কপি) |
| **data/ মোট** | **27.1G** | **3238** | **51,349,563** | |

## ২. মূল ফাইলসমূহ (যাচাইয়ের জন্য)

| ফাইল | আকার | সারি/লাইন | তারিখ | tracked? |
|---|---:|---:|---|---|
| `data/good quality/bn_ja_all_by_category.json` | 1.1M | 12,045 (records=1182) | 2026-12-14 | False |
| `data/processed/research_v1_train.jsonl` | 2.8G | 6,564,346 | 2026-12-09 | False |
| `data/processed/research_v1_dev.jsonl` | 58.3M | 133,024 | 2026-12-09 | False |
| `data/processed/release_v1_train.jsonl` | 548.9M | 1,088,301 | 2026-12-09 | False |
| `data/processed/release_v1_dev.jsonl` | 11.0M | 21,822 | 2026-12-09 | False |
| `data/processed/train_v1_balanced.jsonl` | 380.1M | 891,893 | 2026-12-09 | False |
| `data/processed/dev_v1_small.jsonl` | 1.1M | 2,000 | 2026-12-09 | False |
| `data/processed/train_100k_cjk_filtered.jsonl` | 8.0M | 14,434 | 2026-12-14 | False |
| `data/processed/train_100k_clean.jsonl` | 43.7M | 74,434 | 2026-12-14 | False |
| `data/interim/samanantar_bn.jsonl` | 619.5M | 1,500,000 | 2026-12-09 | False |
| `data/interim/mono/bnwiki.jsonl` | 1.2G | 3,000,000 | 2026-12-09 | False |
| `kaggle/data/train_100k.jsonl` | 51.3M | 99,943 | 2026-12-09 | False |
| `data/interim/_tiny100_train.jsonl` | 35.3K | 100 | 2026-12-14 | False |
| `data/interim/_tiny20_heldout.jsonl` | 6.8K | 20 | 2026-12-14 | False |
| `data/interim/_smoke.jsonl` | 16.8K | 20 | 2026-12-09 | False |

## ৩. Interim পরিষ্কার ডেটা (data/interim/opus_cjk/*.jsonl)

| ফাইল | আকার | লাইন |
|---|---:|---:|
| `data/interim/opus_cjk/ja_ALT.jsonl` | 9.2M | 12,788 |
| `data/interim/opus_cjk/ja_CCMatrix.jsonl` | 531.2M | 1,326,919 |
| `data/interim/opus_cjk/ja_KDE4.jsonl` | 4.7M | 13,168 |
| `data/interim/opus_cjk/ja_MultiCCAligned.jsonl` | 498.7M | 1,013,454 |
| `data/interim/opus_cjk/ja_OpenSubtitles.jsonl` | 129.7M | 364,246 |
| `data/interim/opus_cjk/ja_TED2020.jsonl` | 4.7M | 8,359 |
| `data/interim/opus_cjk/ja_WikiMatrix.jsonl` | 12.7M | 28,576 |
| `data/interim/opus_cjk/ja_XLEnt.jsonl` | 70.8M | 241,671 |
| `data/interim/opus_cjk/ko_CCMatrix.jsonl` | 325.2M | 758,526 |
| `data/interim/opus_cjk/ko_KDE4.jsonl` | 3.4M | 9,866 |
| `data/interim/opus_cjk/ko_MultiCCAligned.jsonl` | 265.9M | 568,276 |
| `data/interim/opus_cjk/ko_OpenSubtitles.jsonl` | 878.9M | 2,488,255 |
| `data/interim/opus_cjk/ko_TED2020.jsonl` | 5.1M | 8,927 |
| `data/interim/opus_cjk/ko_WikiMatrix.jsonl` | 6.8M | 15,316 |
| `data/interim/opus_cjk/ko_XLEnt.jsonl` | 60.6M | 211,073 |
| `data/interim/opus_cjk/zh_ALT.jsonl` | 8.7M | 12,886 |
| `data/interim/opus_cjk/zh_CCMatrix.jsonl` | 559.7M | 1,407,056 |
| `data/interim/opus_cjk/zh_TED2020.jsonl` | 342.3K | 682 |
| `data/interim/opus_cjk/zh_WikiMatrix.jsonl` | 9.4M | 20,858 |
| `data/interim/opus_cjk/zh_XLEnt.jsonl` | 55.9M | 199,773 |

## ৪. Raw ডেটা (data/raw) — corpus-দল অনুযায়ী মোট

| গ্রুপ | আকার | ফাইল |
|---|---:|---:|
| `data/raw/mono` | 528.9M | 1 |
| `data/raw/opus` | 2.7G | 82 |
| `data/raw/opus_cjk` | 2.6G | 137 |
| `data/raw/samanantar` | 1.1G | 6 |

## ৫. Eval ডেটা

| অবস্থান | আকার | ফাইল | লাইন |
|---|---:|---:|---:|
| `data/eval/flores/devtest` | 2.3M | 5 | 5,060 |
| `data/eval/flores/dev` | 4.6M | 10 | 10,045 |
| `data/eval/flores200` | 105.6M | 420 | 105,279 |
| `data/eval/bn_ja_goodquality_dev.jsonl` | 103.0K | 118 |
| `data/eval/bn_ja_goodquality_test.jsonl` | 78.9K | 118 |
| `data/eval/flores200_en_dev.jsonl` | 634.5K | 997 |
| `data/eval/flores200_en_devtest.jsonl` | 666.7K | 1,012 |
| `data/eval/flores200_ja_dev.jsonl` | 668.3K | 997 |
| `data/eval/flores200_ja_devtest.jsonl` | 700.8K | 1,012 |
| `data/eval/flores200_ko_dev.jsonl` | 659.8K | 997 |
| `data/eval/flores200_ko_devtest.jsonl` | 692.1K | 1,012 |
| `data/eval/flores200_zh_dev.jsonl` | 626.5K | 997 |
| `data/eval/flores200_zh_devtest.jsonl` | 655.6K | 1,012 |
| `data/eval/flores_en_dev.jsonl` | 604.3K | 997 |
| `data/eval/flores_en_devtest.jsonl` | 636.1K | 1,012 |
| `data/eval/flores_ja_dev.jsonl` | 638.1K | 997 |
| `data/eval/flores_ja_devtest.jsonl` | 670.2K | 1,012 |
| `data/eval/flores_ko_dev.jsonl` | 629.6K | 997 |
| `data/eval/flores_ko_devtest.jsonl` | 661.4K | 1,012 |
| `data/eval/flores_zh_dev.jsonl` | 596.3K | 997 |
| `data/eval/flores_zh_devtest.jsonl` | 625.0K | 1,012 |
| `data/eval/in22_conv.jsonl` | 588.9K | 1,503 |
| `data/eval/in22_gen.jsonl` | 746.4K | 1,024 |

## ৬. বংশলতিকা (lineage)

```
data/raw/ (OPUS, BPCC sample, Samanantar, Wikipedia, FLORES, IN22, ALT)
  -> data/interim/ (পরিষ্কার: en-bn 6,402,547 · CJK interim shards · Samanantar 1.5M · bnwiki mono)
     -> data/processed/ mixes: research_v1 (6,564,346/133,024) · release_v1 (1,088,301/21,822)
        · train_v1_balanced (891,893)
     -> kaggle/data/train_100k.jsonl (99,943: en60k zh15k ja14943 ko10k)  [Kaggle dataset anukom-data-v1]
     -> data/processed/train_100k_clean.jsonl NEW (74,434: en60k + filtered CJK 14,434)
data/good quality/bn_ja_all_by_category.json (1,182 verified pairs, আজকের মার্জ)
  -> data/interim/_tiny100_train.jsonl + _tiny20_heldout.jsonl (Gate-1, বাক্য-ভাগ)
data/eval/ FLORES dev/devtest (1400+ নমুনা/ভাষায় উপলব্ধ সেট) — মূল্যায়ন, ট্রেনিং নয়
```

## ৭. Cloud / Git অবস্থান

- **GitHub:** শুধু কোড, রিপোর্ট, manifests (tracked)। ডেটা ফাইল commit হয় না (.gitignore: data/processed|raw|interim|eval|gold|synthetic)। `data/good quality/` untracked local-only।
- **Kaggle cloud datasets:** `anukom-data-v1` (train_100k স্ন্যাপশট + dev/eval), `anukom-ckpt-2000` (mT5 checkpoint-2000, resume-এর জন্য)।
- **Kaggle outputs (local copies):** `kaggle/output*` — adapters/checkpoints/predictions (ডেটা নয়, মডেল আর্টিফ্যাক্ট)।
- **HF cache (~/.cache/huggingface):** nllb-600M, comet-da, xlm-roberta-large (মডেল, ডেটা নয়)। LaBSE ডাউনলোড হয়নি (401)।

## ৮. নিজে যাচাই করার কমান্ড

```bash
wc -l data/processed/research_v1_train.jsonl data/processed/train_100k_clean.jsonl kaggle/data/train_100k.jsonl
head -1 data/processed/train_100k_clean.jsonl
python3 -c "import json; d=json.load(open('data/good quality/bn_ja_all_by_category.json')); print(d['total'], sum(len(v) for v in d['categories'].values()))"
du -sh data/*   # ডিরেক্টরি আকার
git status --short   # tracked/untracked অবস্থা
```
