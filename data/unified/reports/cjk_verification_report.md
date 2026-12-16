# CJK→Bengali cleaned corpus — semantic verification report

- Total pairs verified one-by-one: **58,946** (`ja-bn` 27,939 + `ko-bn` 12,240 + `zh-bn` 18,767)
- Categories: **very_good 31,364** (53.21%), **medium 18,254** (30.97%), **rejected 9,328** (15.82%)
- Chunks: **197** (300 pairs per chunk; last chunk 146 pairs), all validated against input ids/order.

## Outputs

- All verified rows with `quality`, `quality_reason`, `quality_issues`, `quality_auto_flags`:
  `data/unified/verified/cjk/{ja,ko,zh}-bn/{ja,ko,zh}_bn_verified.jsonl` and `cjk_all_verified.jsonl`
- Category files (per language): `data/unified/verified/cjk/{lang}-bn/by_quality/{very_good,medium,rejected}/{lang}_bn.jsonl`
- Category files (combined): `data/unified/verified/cjk/by_quality/{very_good,medium,rejected}/cjk_all.jsonl`
- Progress: `data/unified/reports/cjk_verification_progress.json`
- Summary: `data/unified/reports/cjk_verification_summary.json`

## By language

| Language pair | Total verified | very_good | medium | rejected |
|---|---:|---:|---:|---:|
| `ja-bn` | 27939 | 14631 | 8789 | 4519 |
| `ko-bn` | 12240 | 6549 | 3509 | 2182 |
| `zh-bn` | 18767 | 10184 | 5956 | 2627 |

## By source corpus

| Corpus | Total | very_good | medium | rejected | rejected % |
|---|---:|---:|---:|---:|---:|
| `ALT` | 22914 | 14231 | 7615 | 1068 | 4.7% |
| `WikiMatrix` | 21381 | 7417 | 6381 | 7583 | 35.5% |
| `TED2020` | 9984 | 6374 | 3287 | 323 | 3.2% |
| `KDE4` | 4667 | 3342 | 971 | 354 | 7.6% |

## Method

- Every pair was judged individually in 197 chunks (300 rows each) against the rubric in
  `data/unified/verification_large/cjk/INSTRUCTIONS.md`:
  `very_good` = full meaning preserved, fluent natural Bengali, no omission/addition/error;
  `medium` = core meaning preserved but minor non-fatal nuance/fluency/register issues;
  `rejected` = meaning changed/mistranslated, wrong number/name/negation, significant omission/addition,
  unreadable, repetition, or script/foreign-language contamination.
- Deterministic QA (`scripts/auto_qa_cjk.py`) produced diagnostic flags for script, foreign-language,
  number-glyph, quote-balance, whitespace anomalies. These are retained in `quality_auto_flags` and are
  not used as automatic overrides because legitimate quoted names/symbols occur in this pool.
- `scripts/finalize_cjk_verification.py` validates every verdict file against its chunk (line count, id order,
  duplicate ids) before merging; the final merge reported no errors.
