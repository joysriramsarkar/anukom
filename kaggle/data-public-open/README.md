# Anukom — Bengali parallel clean dataset (open licenses)

**বাংলা সারাংশ:** খোলা-লাইসেন্সের সোর্স থেকে পরিষ্কার করা ৪ ভাষার (en/zh/ja/ko) সমান্তরাল কর্পাস — ৮,১৪,৬২৫টি অনন্য জোড়া, সবগুলো বাংলা লক্ষ্যে, সাথে FLORES-২০০ ইভাল স্লাইস। লাইসেন্স: CC-BY-SA-4.0।

Cleaned en, ja, ko, zh → Bengali parallel corpus for training and evaluating
Many-to-One Bengali translation models. **License: CC-BY-SA-4.0** (see ATTRIBUTION.md).

## Row schema

| Field | Meaning |
|---|---|
| `id` | row identifier |
| `source`, `target` | source sentence, Bengali translation |
| `src_lang`, `tgt_lang` | source language code, target language (`bn`) |
| `corpus` | upstream corpus of the row (e.g. ALT, WikiMatrix) |
| `domain`, `style`, `split` | subject area, tone/register, split |
| `provenance` | how the row was produced |
| `license`, `license_tier` | per-row upstream license and its tier |

## Contents

- `bn_parallel_clean_train.jsonl` — **814,625** unique pairs. Fields:
  `id, src_lang, tgt_lang, source, target, domain, style, provenance,
  license, license_tier, corpus, split`.
  Per-row `corpus` / `license` records the upstream source.
  By source language: {"en": 770330, "ja": 20945, "ko": 4761, "zh": 18589}
- `eval.zip` — FLORES-200 devtest slices (200 sentences/lang, 4 langs → bn),
  same ids as Anukom benchmark runs.

## Cleaning applied

- Script/length/whitened alignment, garbled-Bengali, repetition and entity/number
  quality filters (kept 814,625 of the release-tier clean set).
- Exact normalized dedup within the dataset (0 duplicates removed).
- 13-gram decontamination against FLORES-200 dev/devtest, IN22 and curated bn-ja
  eval (29 pairs removed: {'ALT': 29}).
- No text rewriting.

## License

Dataset as a whole: **CC-BY-SA-4.0** (required by the WikiMatrix CC-BY-SA-4.0
component; Anuvaad/ALT are CC-BY-4.0, which is compatible). Full attribution,
links and modification notes are in `ATTRIBUTION.md`. Redistribution must
keep attribution and share alike.

## Not in this dataset

Private research tiers (NC Samanantar/GlobalVoices, NC-ND TED2020, unknown
CCAligned/OpenSubtitles/BPCC, GPL GNOME/KDE4/Ubuntu, research-only QED,
AI-generated bn-ja corpus) are intentionally excluded — see ATTRIBUTION.md.
