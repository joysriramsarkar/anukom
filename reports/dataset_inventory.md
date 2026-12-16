# Dataset Inventory — measured on disk

Generated on **2026-12-15** by `scripts/verify_data_inventory.py`. Every number below (sizes, file counts, rows, dedup counts) is measured by that script from the files on disk (dedup counts are read from `data/processed/dedup_summary.json`, produced by `scripts/dedup_corpora.py`).

Row counts are actual newline counts of `.jsonl` files (fast binary scan). `du -sh` values are from the system `du -sh` command. `data/eval/legacy/` was **not** created: the `data/eval/flores_*` copies are still referenced by `scripts/make_kaggle_data.py` and `scripts/run_baselines.sh` (and the logical set names in `configs/data.yaml`), so they were left in place; the newer `flores200_*` files are the canonical FLORES-200 slices.

## 1. Directory summary (`data/*` subdirectories)

| Location | `du -sh` | Files (recursive) | `.jsonl` files | `.jsonl` rows | All counted text lines | Git status |
|---|---:|---:|---:|---:|---:|---|
| `data/cards` | 8.0K | 1 | 0 | 0 | 14 | tracked |
| `data/eval` | 131M | 449 | 30 | 28,880 | 31,121 | ignored (`data/eval/`) |
| `data/gold` | 4.0K | 0 | 0 | 0 | 0 | ignored; empty |
| `data/good quality` | 2.8M | 4 | 0 | 0 | 34,889 | tracked/untracked mix — local curated corpus |
| `data/interim` | 14G | 2545 | 64 | 27,660,814 | 27,998,799 | ignored (`data/interim/`) |
| `data/manifests` | 28K | 3 | 0 | 0 | 545 | tracked (`!data/manifests/*.md|yaml`) |
| `data/processed` | 14G | 27 | 19 | 30,354,141 | 30,355,474 | ignored (`data/processed/`) |
| `data/raw` | 7.0G | 226 | 0 | 0 | 1,019 | ignored (`data/raw/`) |
| `data/synthetic` | 4.0K | 0 | 0 | 0 | 0 | ignored; empty |
| **`data/` total** | **35G** | **3255** | **113** | **58,043,835** | **58,421,861** | |
| `kaggle/data` | 53M | 7 | 6 | 102,743 | 102,754 | local Kaggle snapshot |

## 2. Key files (measured)

| File | Size | Rows / lines | Date | Tracked? |
|---|---:|---:|---|---|
| `data/processed/en_bn_dedup.jsonl` | 3.3G | 7,751,907 | 2026-12-15 | False |
| `data/processed/release_v1_train_clean_dedup.jsonl` | 32.2M | 48,990 | 2026-12-15 | False |
| `data/processed/train_v1_balanced_clean_dedup.jsonl` | 6.9M | 10,050 | 2026-12-15 | False |
| `data/processed/research_v1_train.jsonl` | 2.8G | 6,564,346 | 2026-12-09 | False |
| `data/processed/research_v1_train_clean.jsonl` | 2.5G | 5,071,254 | 2026-12-14 | False |
| `data/processed/research_v1_dev.jsonl` | 58.3M | 133,024 | 2026-12-09 | False |
| `data/processed/release_v1_train.jsonl` | 548.9M | 1,088,301 | 2026-12-09 | False |
| `data/processed/release_v1_train_clean.jsonl` | 486.4M | 842,406 | 2026-12-14 | False |
| `data/processed/release_v1_dev.jsonl` | 11.0M | 21,822 | 2026-12-09 | False |
| `data/processed/train_v1_balanced.jsonl` | 380.1M | 891,893 | 2026-12-09 | False |
| `data/processed/train_v1_balanced_clean.jsonl` | 275.8M | 538,006 | 2026-12-14 | False |
| `data/processed/dev_v1_small.jsonl` | 1.1M | 2,000 | 2026-12-09 | False |
| `data/processed/train_100k_cjk_filtered.jsonl` | 8.0M | 14,434 | 2026-12-14 | False |
| `data/processed/train_100k_clean.jsonl` | 43.7M | 74,434 | 2026-12-14 | False |
| `data/processed/train_100k_clean_v2.jsonl` | 42.6M | 71,592 | 2026-12-14 | False |
| `data/interim/samanantar_bn.jsonl` | 619.5M | 1,500,000 | 2026-12-09 | False |
| `data/interim/samanantar_bn_clean.jsonl` | 623.9M | 1,405,283 | 2026-12-14 | False |
| `data/interim/bpcc_bn.jsonl` | 68.0M | 115,195 | 2026-12-09 | False |
| `data/interim/bpcc_bn_clean.jsonl` | 67.9M | 115,162 | 2026-12-14 | False |
| `data/interim/mono/bnwiki.jsonl` | 1.2G | 3,000,000 | 2026-12-09 | False |
| `kaggle/data/train_100k.jsonl` | 51.3M | 99,943 | 2026-12-09 | False |
| `data/interim/_tiny100_train.jsonl` | 35.1K | 100 | 2026-12-15 | False |
| `data/interim/_tiny20_heldout.jsonl` | 7.1K | 20 | 2026-12-15 | False |
| `data/interim/_smoke.jsonl` | 16.8K | 20 | 2026-12-09 | False |
| `data/good quality/bn_ja_all_by_category.json` | 1.3M | 15,061 (records=1,482) | 2026-12-14 | True |
| `data/good quality/bn_ja_all_by_category_v2.json` | 1.3M | 18,025 (records=1,482) | 2026-12-15 | False |

## 3. Interim OPUS en→bn shards (`data/interim/opus/*.jsonl`)

| File | Size | Rows |
|---|---:|---:|
| `data/interim/opus/ALT.jsonl` | 11.7M | 16,818 |
| `data/interim/opus/Anuvaad.jsonl` | 297.8M | 548,697 |
| `data/interim/opus/CCAligned.jsonl` | 1.1G | 2,323,842 |
| `data/interim/opus/GNOME.jsonl` | 5.3M | 14,825 |
| `data/interim/opus/GlobalVoices.jsonl` | 73.2M | 120,685 |
| `data/interim/opus/KDE4.jsonl` | 5.6M | 16,856 |
| `data/interim/opus/OpenSubtitles.jsonl` | 1.0G | 3,117,761 |
| `data/interim/opus/QED.jsonl` | 342.6K | 416 |
| `data/interim/opus/TED2020.jsonl` | 5.3M | 9,645 |
| `data/interim/opus/Tatoeba.jsonl` | 1.3M | 4,078 |
| `data/interim/opus/Ubuntu.jsonl` | 1.1M | 3,298 |
| `data/interim/opus/WikiMatrix.jsonl` | 128.6M | 225,626 |
| **opus total** | **2.7G** | **6,402,547** |

## 4. Interim clean CJK shards (`data/interim/opus_cjk/*.jsonl`)

| File | Size | Rows |
|---|---:|---:|
| `data/interim/opus_cjk/ja_ALT.jsonl` | 9.5M | 12,788 |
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

## 5. Raw data (`data/raw`) by second-level group

| Group | `du -sh` | Files |
|---|---:|---:|
| `data/raw/mono` | 529M | 1 |
| `data/raw/opus` | 2.8G | 82 |
| `data/raw/opus_cjk` | 2.6G | 137 |
| `data/raw/samanantar` | 1.2G | 6 |

## 6. Eval data (`data/eval`)

| Location | Size | Files | Rows / lines |
|---|---:|---:|---:|
| `data/eval/flores/` | 4.8M | 11 | 10,045 JSONL rows |
| `data/eval/flores200/` | 102M | 412 | 0 JSONL rows |
| `data/eval/in22_conv/` | 5.2M | 3 | 0 JSONL rows |
| `data/eval/in22_gen/` | 7.4M | 3 | 0 JSONL rows |
| `data/eval/bn_ja_goodquality_dev.jsonl` | 96.9K | 1 | 118 |
| `data/eval/bn_ja_goodquality_test.jsonl` | 96.8K | 1 | 118 |
| `data/eval/flores200_en_dev.jsonl` | 634.5K | 1 | 997 |
| `data/eval/flores200_en_devtest.jsonl` | 666.7K | 1 | 1,012 |
| `data/eval/flores200_ja_dev.jsonl` | 668.3K | 1 | 997 |
| `data/eval/flores200_ja_devtest.jsonl` | 700.8K | 1 | 1,012 |
| `data/eval/flores200_ko_dev.jsonl` | 659.8K | 1 | 997 |
| `data/eval/flores200_ko_devtest.jsonl` | 692.1K | 1 | 1,012 |
| `data/eval/flores200_zh_dev.jsonl` | 626.5K | 1 | 997 |
| `data/eval/flores200_zh_devtest.jsonl` | 655.6K | 1 | 1,012 |
| `data/eval/flores_en_dev.jsonl` | 604.3K | 1 | 997 |
| `data/eval/flores_en_devtest.jsonl` | 636.1K | 1 | 1,012 |
| `data/eval/flores_ja_dev.jsonl` | 638.1K | 1 | 997 |
| `data/eval/flores_ja_devtest.jsonl` | 670.2K | 1 | 1,012 |
| `data/eval/flores_ko_dev.jsonl` | 629.6K | 1 | 997 |
| `data/eval/flores_ko_devtest.jsonl` | 661.4K | 1 | 1,012 |
| `data/eval/flores_zh_dev.jsonl` | 596.3K | 1 | 997 |
| `data/eval/flores_zh_devtest.jsonl` | 625.0K | 1 | 1,012 |
| `data/eval/in22_conv.jsonl` | 588.9K | 1 | 1,503 |
| `data/eval/in22_gen.jsonl` | 746.4K | 1 | 1,024 |

Legacy note: `data/eval/flores_*.jsonl` (8 files, 8,036 pair rows) are older FLORES copies; the newer `data/eval/flores200_*.jsonl` are the canonical FLORES-200 slices. 8,028/8,036 legacy pair rows exactly match a pair in the corresponding `flores200_*` file (differences: flores_zh_dev.jsonl, flores_zh_devtest.jsonl). The legacy files are referenced on disk by `scripts/make_kaggle_data.py` and `scripts/run_baselines.sh` (and by the logical eval-set names in `configs/data.yaml`), so they were left in place and not moved to `data/eval/legacy/`.

## 7. Cross-corpus exact dedup (`data/processed/*_dedup.jsonl`)

Produced by `scripts/dedup_corpora.py` (SHA-1 of normalized source+langs+normalized target+langs; NFC, lowercase, collapse whitespace for hashing only; first-seen wins; outputs preserve rows).

| Stage / input set | Input rows | Unique rows kept | Dup rows dropped | Dup rate | Output |
|---|---:|---:|---:|---:|---|
| `en_bn` | 7,922,992 | 7,751,907 | 171,085 | 2.16% | `data/processed/en_bn_dedup.jsonl` |
| `release` | 842,406 | 48,990 | 793,416 | 94.18% | `data/processed/release_v1_train_clean_dedup.jsonl` |
| `balanced` | 538,006 | 10,050 | 527,956 | 98.13% | `data/processed/train_v1_balanced_clean_dedup.jsonl` |

Duplicate breakdown for the en→bn union by source (first-seen order opus → samanantar → bpcc):

| Source group | Files | Input rows | Unique kept | Duplicates dropped | Dup rate |
|---|---:|---:|---:|---:|---:|
| `opus` | 12 | 6,402,547 | 6,401,130 | 1,417 | 0.02% |
| `samanantar` | 1 | 1,405,283 | 1,235,797 | 169,486 | 12.06% |
| `bpcc` | 1 | 115,162 | 114,980 | 182 | 0.16% |

**Corrected unique-data statement:** the headline en→bn union is 7,922,992 input rows, of which **7,751,907** are unique exact pairs after normalization. Adding the disjoint `release_v1_train_clean` and `train_v1_balanced_clean` outputs (48,990 + 10,050 new rows) gives **7,810,947** unique rows across all three outputs (from 9,303,404 input rows, 1,492,457 duplicates dropped, 16.04% dup rate). The old 7.9M en→bn headline was not a unique count.

## 8. Lineage

```
data/raw/ (OPUS en-bn + CJK, Samanantar, Wikipedia, BPCC sample, eval zips)
  -> data/interim/ clean shards: opus + samanantar + bpcc = 7,922,992 rows -> data/processed/en_bn_dedup.jsonl (7,751,907 unique)
  -> release_v1_train_clean.jsonl (842,406 rows) -> release_v1_train_clean_dedup.jsonl (48,990 new unique)
  -> train_v1_balanced_clean.jsonl (538,006 rows) -> train_v1_balanced_clean_dedup.jsonl (10,050 new unique)
data/processed/ legacy mixes: research_v1_train*, release_v1_*, train_v1_balanced*
data/eval/ FLORES+/FLORES-200/IN22 eval slices — evaluation only, not training
data/good quality/ curated bn-ja corpus — local verified data
```

## 9. Verify yourself

```bash
.venv/bin/python scripts/verify_data_inventory.py
du -sh data/*
wc -l data/processed/*_dedup.jsonl
git status --short
```
