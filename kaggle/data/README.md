# Anukom training data v1 (`joysriramsarkar/anukom-data-v1`)

**বাংলা সারাংশ:** Anukom-এর প্রথম SFT ডেটাসেট — ৪ ভাষা (en/zh/ja/ko) থেকে বাংলায় অনুবাদের ৯৯,৯৪৩টি ট্রেনিং সারি + ২,০০০টি en→bn dev সারি। প্রতিটি সারিতে নিজস্ব লাইসেন্স/উৎস-তথ্য আছে।

## Overview

First-generation supervised fine-tuning (SFT) mix for the Anukom
multilingual→Bengali translation models. 4 source languages (English,
Chinese, Japanese, Korean) → Bengali.

## Files

| File | Rows | Contents |
|---|---:|---|
| `train_100k.jsonl` | 99,943 | training mix (en 60,000 · ja 14,943 · zh 15,000 · ko 10,000) |
| `dev_2k.jsonl` | 2,000 | en→bn dev split |
| `eval.zip` | 140 KB | `eval/flores_{en,ja,zh,ko}_200.jsonl` (200 sents each) |

## Schema (per JSONL row)

| Field | Meaning |
|---|---|
| `id` | row identifier |
| `source`, `target` | source sentence, Bengali translation |
| `src_lang`, `tgt_lang` | source language code, target language (`bn`) |
| `domain`, `style`, `split` | subject area, tone/register, split name |
| `provenance` | how the row was produced (corpus or model) |
| `license`, `license_tier` | per-row upstream license and its tier |

## Provenance & licensing

Mixed upstream sources; **each row carries its own `license` and
`license_tier`** fields. This dataset is private and is not a
relicensing of the underlying text. Respect each upstream license
when reusing.

## Intended use

Training/evaluating multilingual→Bengali translation models.
