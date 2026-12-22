# Anukom Track-A release-tier clean SFT mix (`joysriramsarkar/anukom-data-release-clean`)

**বাংলা সারাংশ:** শুধু লাইসেন্স-যাচাই করা সোর্স থেকে বাছা ১,৫৪,২৯৩টি সারির পরিষ্কার SFT মিক্স (en ১,০৯,৯৯৮ · ja ২০,৯৪৫ · zh ১৮,৫৮৯ · ko ৪,৭৬১) + FLORES-২০০ ইভাল স্লাইস। এটি `anukom-bn-clean-open` পাবলিক ডেটাসেটের Track-A (রিলিজ-টিয়ার) উপসেট।

## Overview

Track-A (release tier) clean SFT mix derived from the public open
subset `joysriramsarkar/anukom-bn-clean-open` (Anuvaad + ALT
CC-BY-4.0, WikiMatrix CC-BY-SA-4.0 via OPUS). Only license-vetted
sources are included: QED (research-only), GPL, NC/ND and
unknown-license rows are excluded.

## Files

| File | Rows / size | Contents |
|---|---:|---|
| `train_release_clean_mix.jsonl` | 154,293 | clean SFT mix |
| `eval.zip` | 540 KB | `eval/flores_{en,ja,zh,ko}_200.jsonl` |

Language split: en 109,998 · ja 20,945 · zh 18,589 · ko 4,761 (en capped
at 110k, seed 42).

## Processing

Quality filtered, exact-deduplicated, 13-gram decontaminated against
FLORES-200 / IN22 / bn-ja eval.

## Schema (per JSONL row)

| Field | Meaning |
|---|---|
| `id`, `corpus`, `mix_source` | row id, upstream corpus, mix source |
| `source`, `target` | source sentence, Bengali translation |
| `src_lang`, `tgt_lang` | source language, target (`bn`) |
| `domain`, `style`, `split` | subject area, tone/register, split |
| `provenance` | how the row was produced |
| `license`, `license_tier` | per-row upstream license and tier |

## License

Dataset as a whole: **CC-BY-SA-4.0** (WikiMatrix component). See
ATTRIBUTION.md in `anukom-bn-clean-open` for sources, links and
modification notes.

## Intended use

Training and evaluating multilingual→Bengali translation models on
license-vetted data.
