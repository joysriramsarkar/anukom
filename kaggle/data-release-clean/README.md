# Anukom Track-A release-tier clean SFT mix (`joysriramsarkar/anukom-data-release-clean`)

**বাংলা সারাংশ:** শুধু লাইসেন্স-যাচাই করা সোর্স থেকে বাছা ১,৫৪,২৯৩টি সারির পরিষ্কার SFT মিক্স (en ১,০৯,৯৯৮ · ja ২০,৯৪৫ · zh ১৮,৫৮৯ · ko ৪,৭৬১) + রিলিজের জন্য প্রস্তুত NFC-সংশোধিত train/dev স্প্লিট + FLORES-২০০ ইভাল স্লাইস। এটি `anukom-bn-clean-open` পাবলিক ডেটাসেটের Track-A (রিলিজ-টিয়ার) উপসেট।

## Overview

Track-A (release tier) clean SFT mix derived from the public open
subset `joysriramsarkar/anukom-bn-clean-open` (Anuvaad + ALT
CC-BY-4.0, WikiMatrix CC-BY-SA-4.0 via OPUS). Only license-vetted
sources are included: QED (research-only), GPL, NC/ND and
unknown-license rows are excluded.

## Files

| File | Rows / size | Contents |
|---|---:|---|
| `train_release_clean_mix.jsonl` | 154,293 | audited clean SFT mix |
| `sft_release_clean_v1.jsonl` | 151,057 | release train split: NFC + nukta-fixed, filtered, deduped, decontaminated |
| `sft_release_clean_v1.dev.jsonl` | 3,083 | release dev split (2% per language, seed 42) |
| `eval.zip` | 137 KB | `eval/flores_{en,ja,zh,ko}_200.jsonl` |

Language split of the raw mix: en 109,998 · ja 20,945 · zh 18,589 · ko 4,761
(en capped at 110k, seed 42).

Prebuilt split counts: train 151,057 (en 107,792 · ja 20,458 · zh 18,147 ·
ko 4,660; CC-BY-4.0 99,870 · CC-BY-SA-4.0 51,187) and dev 3,083
(en 2,200 · ja 418 · zh 370 · ko 95). Derivation script:
`scripts/prepare_sft_release_clean.py` in the Anukom repo.

## Processing

Quality filtered, exact-deduplicated, 13-gram decontaminated against
FLORES-200 / IN22 / bn-ja eval. The prebuilt split additionally applies NFC
normalization with precomposed Bengali nukta letters (ড়/ঢ়/য়), exact-source
decontamination against the full FLORES+ dev/devtest and IN22 sets, and a
deterministic 98/2 train/dev split per language.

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

Dataset as a whole: **CC-BY-SA-4.0** (WikiMatrix component). Rows marked
`CC-BY-4.0` come from Anuvaad and ALT. See `ATTRIBUTION.md` in
`anukom-bn-clean-open` for sources, links and modification notes; redistribution
must retain attribution and CC-BY-SA-4.0 share-alike terms for the WikiMatrix
component.

## Intended use

Training and evaluating multilingual→Bengali translation models on
license-vetted data. The prebuilt split is the exact training input for
`joysriramsarkar/anukom-train-release-clean`.
