# Anukom balanced training mix v1 (`joysriramsarkar/anukom-data-balanced`)

**বাংলা সারাংশ:** ৪ ভাষার (en/zh/ja/ko → bn) সুষম SFT মিক্স — মোট ৮,৯১,৮৯৩ সারি (en ৬,০০,০০০ · ja ১,৩৩,৮৩০ · ko ৮০,৮৩৯ · zh ৭৭,২২৪)। প্রতিটি সারিতে নিজস্ব লাইসেন্স ও উৎস-তথ্য আছে।

## Overview

Balanced 4-language → Bengali SFT mix used for the mT5/NLLB training
runs. English is capped at 600k rows; the CJK languages are included in
proportion to the cleaned pool.

## Files

| File | Rows |
|---|---:|
| `train_v1_balanced.jsonl` | 891,893 |
| `eval.zip` | FLORES-200 slices, 200 sents/lang (en/ja/zh/ko → bn) |

Language split: en 600,000 · ja 133,830 · ko 80,839 · zh 77,224.

## Schema (per JSONL row)

| Field | Meaning |
|---|---|
| `id` | row identifier |
| `source`, `target` | source sentence, Bengali translation |
| `src_lang`, `tgt_lang` | source language code, target language (`bn`) |
| `domain`, `style`, `split` | subject area, tone/register, split name |
| `provenance` | how the row was produced |
| `license`, `license_tier` | per-row upstream license and its tier |

## Provenance & licensing

Mixed upstream sources (OPUS corpora, BPCC, Samanantar and others);
each row carries its own `license`/`license_tier`. Private dataset; no
new license is granted over the underlying text. See
`joysriramsarkar/anukom-bn-clean-open` ATTRIBUTION for the public open
subset's source list.

## Intended use

Training/evaluating multilingual→Bengali translation models. FLORES
eval slices are available in the sibling `anukom-data-clean` and
`anukom-data-release-clean` datasets.
