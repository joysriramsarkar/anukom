# Anukom 100k very-good SFT mix v1 (`joysriramsarkar/anukom-data-sft-100k`)

**বাংলা সারাংশ:** শুধু very-good-মানের ১,০০,০০০ সারির SFT মিক্স (en ৫০,০০০ · ja ২৫,০০০ · zh ১৫,০০০ · ko ১০,০০০), ৪ ভাষা → বাংলা।

## Overview

High-quality subset mix of 100,000 rows (en 50,000 · ja 25,000 · zh
15,000 · ko 10,000) used for supervised fine-tuning of the Anukom
Bengali translation models.

## Files

| File | Rows |
|---|---:|
| `train_100k_v1.jsonl` | 100,000 |

## Schema (per JSONL row)

| Field | Meaning |
|---|---|
| `source`, `target` | source sentence, Bengali translation |
| `src_lang`, `tgt_lang` | source language, target language (`bn`) |
| `provenance` | how the row was produced |
| `quality` | quality label of the pair |

## License

Declared CC-BY-4.0 at the dataset level. Rows are derived from
UPSTREAM corpora with their own licenses - check the originating
corpus before commercial reuse.
