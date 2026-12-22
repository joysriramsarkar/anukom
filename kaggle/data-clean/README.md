# Anukom cleaned balanced SFT mix v2 (`joysriramsarkar/anukom-data-clean`)

**বাংলা সারাংশ:** পরিষ্কার করা ৪ ভাষার (en/zh/ja/ko → bn) SFT মিক্স — ১,৭১,০৮১ সারি (en ১,০৯,৩৯১ · ja ৩০,৬৮৩ · zh ১৮,৭৬৭ · ko ১২,২৪০) + FLORES-২০০ ইভাল স্লাইস (`eval.zip`)।

## Overview

Quality-filtered, deduplicated and decontaminated 4-language →
Bengali SFT mix. This is the cleaned version of the balanced mix used
for the `anukom-train-clean` kernel.

## Files

| File | Rows / size | Contents |
|---|---:|---|
| `train_v1_clean_mix.jsonl` | 171,081 | cleaned training mix |
| `eval.zip` | 540 KB | `eval/flores_{en,ja,zh,ko}_200.jsonl` (200 sents each) |

Language split of the training mix: en 109,391 · ja 30,683 · zh 18,767 · ko 12,240.

## Processing

- script / length / whitened-text / garble / repetition / entity checks,
- exact deduplication inside the mix,
- 13-gram decontamination against FLORES-200 / IN22 / bn-ja eval.

## Schema (per JSONL row)

| Field | Meaning |
|---|---|
| `id`, `corpus`, `mix_source` | row id, originating corpus, which mix it came from |
| `source`, `target` | source sentence, Bengali translation |
| `src_lang`, `tgt_lang` | source language, target language (`bn`) |
| `domain`, `style`, `split` | subject area, tone/register, split |
| `align_score` | alignment score where available |
| `provenance` | how the row was produced |
| `license`, `license_tier` | per-row upstream license and tier |

## Provenance & licensing

**Mixed upstream licenses** — research use. Each row carries its own
`license`, `license_tier`, corpus and provenance. Sources include
Anuvaad/ALT (CC-BY-4.0), WikiMatrix (CC-BY-SA-4.0), Samanantar
(CC-BY-NC-4.0), GlobalVoices (CC-BY-NC-SA), TED2020 (CC-BY-NC-ND-4.0),
KDE4/GNOME/Ubuntu (GPL/LGPL), Tatoeba (CC-BY-2.0-FR), QED
(research-only), BPCC/CCAligned/OpenSubtitles (unclear/web-mined), and
AI-generated curated bn-ja pairs (license undetermined). Reuse must
follow each upstream license; contact for takedown. The `Other` license
means mixed/upstream licenses, not a new grant.

## Intended use

Training and evaluating multilingual→Bengali translation models.
