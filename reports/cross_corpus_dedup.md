# Cross-Corpus Exact Dedup — en→bn union and v1 mixes

Date: **2026-12-15**  
Script: `scripts/dedup_corpora.py` (`--mode all`)  
Summary: `data/processed/dedup_summary.json`

## Method

- **Exact normalized pair dedup**: key = SHA-1 of
  `normalized_source + "\t" + src_lang + "\t" + normalized_target + "\t" + tgt_lang`.
  Source and target are normalized for hashing only: Unicode **NFC**, **lowercase**,
  collapse whitespace runs to one space and strip. Output rows are written verbatim
  from their first occurrence.
- **Memory-safe streaming**: total input was 4.09 GiB, so the script used a temporary
  SQLite hash table (threshold: 200 MB; smaller inputs use an in-memory dict). It
  never holds corpus lines in RAM.
- **First-seen wins**: inputs were processed in this order — `opus/*.jsonl` (sorted;
  `ALT`, `Anuvaad`, `CCAligned`, `GNOME`, `GlobalVoices`, `KDE4`, `OpenSubtitles`,
  `QED`, `TED2020`, `Tatoeba`, `Ubuntu`, `WikiMatrix`), then
  `samanantar_bn_clean.jsonl`, then `bpcc_bn_clean.jsonl`; for the mixes, the
  en→bn union was processed first, then `release_v1_train_clean.jsonl`, then
  `train_v1_balanced_clean.jsonl`.
- **Stage outputs are mutually disjoint**: `release_v1_train_clean_dedup.jsonl` is
  deduped against the en→bn union + itself; `train_v1_balanced_clean_dedup.jsonl`
  is deduped against the en→bn union + release dedup + itself.
- **Only exact matches are removed.** Near-duplicates / fuzzy paraphrases remain.

## Overall results

| Input set | Input rows | Unique rows kept | Duplicates dropped | Dup rate | Output |
|---|---:|---:|---:|---:|---|
| en→bn union: opus + samanantar + bpcc | 7,922,992 | 7,751,907 | 171,085 | 2.16% | `data/processed/en_bn_dedup.jsonl` |
| `release_v1_train_clean.jsonl` (vs en union + self) | 842,406 | 48,990 | 793,416 | 94.18% | `data/processed/release_v1_train_clean_dedup.jsonl` |
| `train_v1_balanced_clean.jsonl` (vs en union + release + self) | 538,006 | 10,050 | 527,956 | 98.13% | `data/processed/train_v1_balanced_clean_dedup.jsonl` |
| **Combined (3 disjoint outputs)** | **9,303,404** | **7,810,947** | **1,492,457** | **16.04%** | — |

## en→bn duplicate breakdown by source

First-seen order: opus → samanantar → bpcc.

| Source | Input rows | Unique rows kept | Duplicates dropped | Dup rate |
|---|---:|---:|---:|---:|
| opus (12 corpora) | 6,402,547 | 6,401,130 | 1,417 | 0.02% |
| samanantar_bn_clean | 1,405,283 | 1,235,797 | 169,486 | 12.06% |
| bpcc_bn_clean | 115,162 | 114,980 | 182 | 0.16% |
| **Total** | **7,922,992** | **7,751,907** | **171,085** | **2.16%** |

Where the dropped rows came from (duplicate's source → first-seen source):

- **opus internal duplicates (1,417):** CCAligned 799, GNOME 504, Anuvaad 51,
  GlobalVoices 22, KDE4 19, OpenSubtitles 13, QED 7, TED2020 2.
- **samanantar duplicates (169,486): all were already present in opus** —
  Anuvaad 60,286; WikiMatrix 42,723; OpenSubtitles 37,570; GlobalVoices 20,882;
  ALT 2,310; TED2020 1,689; KDE4 1,299; GNOME 1,166; Tatoeba 593; CCAligned 520;
  Ubuntu 424; QED 24. (No samanantar-internal exact duplicates survived its cleaner.)
- **bpcc duplicates (182):** 178 internal to bpcc, 3 already in samanantar,
  1 already in opus/WikiMatrix.

### Mix dedup notes

- `release_v1_train_clean.jsonl` (842,406 rows) is **94.18% duplicate** against the
  en→bn union + itself: 793,416 rows dropped (mostly matched to opus: Anuvaad
  536,162; WikiMatrix 217,690; ALT 16,488; GNOME 9,423; KDE4 7,616; Tatoeba 3,487;
  Ubuntu 2,152; QED 384; tiny counts from other opus/samanantar rows). The 48,990
  kept rows are mostly the CJK portion (`ja` 23,549, `zh` 18,589, `ko` 6,824) plus
  28 `en` rows not present in the en→bn pool.
- `train_v1_balanced_clean.jsonl` (538,006 rows) is **98.13% duplicate** against the
  en→bn union + release + itself: 527,956 rows dropped; 48,965 of those matched
  release rows, and the rest matched opus/samanantar/bpcc rows (top origins:
  CCAligned 157,462; samanantar 115,146; OpenSubtitles 107,973; Anuvaad 51,074;
  WikiMatrix 20,775; GlobalVoices 11,023; bpcc 10,848). The 10,050 kept rows are
  mostly additional CJK rows (`ko` 5,416, `ja` 4,390, `zh` 178) plus 66 `en` rows.

## How much unique data do we actually have?

The old **7,922,992** en→bn headline was **not unique**. After exact normalized
dedup, the en→bn union contains **7,751,907 unique pairs** (171,085 duplicates
dropped, 2.16%). Adding the mutually disjoint `release_v1_train_clean` and
`train_v1_balanced_clean` dedup outputs adds **48,990 + 10,050 = 59,040** new
unique rows, for **7,810,947 unique rows** across the three generated outputs
(from 9,303,404 input rows; 1,492,457 duplicates dropped; 16.04% overall dup rate).

Caveats:
- These are exact-pair dedup counts only; fuzzy/near-duplicate cleanup is separate.
- `data/processed/research_v1_train_clean.jsonl` is another derived mix from the
  same pool and was **not** part of this dedup pass; do not add its 5,071,254 rows
  to the unique total without deduping it too.

## Verification

- Output row counts match the dedup counters exactly:
  `en_bn_dedup.jsonl` = 7,751,907; `release_v1_train_clean_dedup.jsonl` = 48,990;
  `train_v1_balanced_clean_dedup.jsonl` = 10,050.
- Post-run re-scan verified **30/30** sampled dropped rows are normalized-identical
  to a kept row (same normalized source, target and language fields, same SHA-1).
- No parse errors in any input.
