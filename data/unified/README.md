# Anukom — Unified cleaned data

Consolidated by `scripts/consolidate_clean_data.py`.

## 1. Folder structure

| Path | Content | Pairs |
|---|---|---:|
| `by_language/en-bn/en_bn.jsonl` | canonical unique cleaned en→bn (opus + samanantar + bpcc + residual release/balanced) | 7,752,001 |
| `by_language/ja-bn/ja_bn.jsonl` | canonical unique cleaned ja→bn (OPUS/etc., whitened align_score ≥ 0.20) | 27,939 |
| `by_language/ko-bn/ko_bn.jsonl` | canonical unique cleaned ko→bn | 12,240 |
| `by_language/zh-bn/zh_bn.jsonl` | canonical unique cleaned zh→bn | 18,767 |
| `curated/ja-bn/curated_ja_bn.jsonl` | merged curated bn-ja good-quality pairs (v2 + all new batches), canonical ids 1..3481, with verification fields | 3,481 |
| `curated/ja-bn/original_batches/` | hardlinks to original `data/good quality/*.json` source batches (including the new uncleaned ones) | — |
| `curated/ja-bn/by_quality/very_good/curated_ja_bn.jsonl` | অত্যন্ত ভালো মানের curated জোড়া | 3,014 |
| `curated/ja-bn/by_quality/medium/curated_ja_bn.jsonl` | মাঝারি মানের curated জোড়া | 377 |
| `curated/ja-bn/by_quality/rejected/curated_ja_bn.jsonl` | বাতিল curated জোড়া | 90 |
| `synthetic/ja-bn/synthetic_ja_bn_verified.jsonl` | MADLAD-3B synthetic ja→bn (verified, license tier `open`) | 44,317 |
| `synthetic/ja-bn/by_quality/very_good/synthetic_ja_bn.jsonl` | অত্যন্ত ভালো মানের synthetic জোড়া | 18,283 |
| `synthetic/ja-bn/by_quality/medium/synthetic_ja_bn.jsonl` | মাঝারি মানের synthetic জোড়া | 19,706 |
| `synthetic/ja-bn/by_quality/rejected/synthetic_ja_bn.jsonl` | বাতিল synthetic জোড়া | 6,328 |
| `snapshots/` | hardlinks to all cleaned mixes / subset snapshots / cleaned shards on disk | — |
| `reports/` | manifests, verification reports and auto-checks summaries | — |
| `verification/`, `verification_large/` | chunks, per-chunk semantic verdicts, progress and auto-QA flags | — |

Canonical cleaned total: **7,810,947** pairs across 4 language pairs.
Curated bn-ja total: **3,481** pairs
(1999 new pairs added from 9 new files;
2 exact duplicates skipped;
100 original-ID collisions resolved by fresh canonical IDs while preserving `orig_id` and `source_file`).

## 2. Curated bn-ja semantic verification (3,481 pairs, checked one-by-one)

| Category | Bengali | Pairs | Share |
|---|---|---:|---:|
| `very_good` | অত্যন্ত ভালো মানের | 3,014 | 86.58% |
| `medium` | মাঝারি | 377 | 10.83% |
| `rejected` | বাতিল | 90 | 2.59% |

- Full report: `reports/curated_verification_report.md`
- Machine summary: `reports/curated_verification_summary.json`
- Deterministic QA: `verification/auto_checks_summary.json`, `verification/auto_flags.jsonl`
- Every canonical row has `quality`, `quality_reason`, `quality_issues`, `quality_auto_flags`.
- The three category files are mutually exclusive and cover all 3,481 curated pairs exactly once.

## 3. CJK cleaned corpus semantic verification & repair v2 (58,946 pairs)

| Category | Bengali | Pairs | Share |
|---|---|---:|---:|
| `very_good` | অত্যন্ত ভালো মানের | 58,890 | 99.90% |
| `medium` | মাঝারি | 0 | 0.00% |
| `rejected` | বাতিল | 56 | 0.10% |

- Verdict breakdown: `ok_very_good` 27,653 | `repaired_very_good` 31,237 | `rejected` 56 (only corrupted/untranslatable sources).
- By language: `ja-bn` 27,901 `very_good` / 38 `rejected`; `ko-bn` 12,229 `very_good` / 11 `rejected`; `zh-bn` 18,760 `very_good` / 7 `rejected`.
- Backup of v1: `backups/cjk_v1/`. Compressed release: `releases/cjk_verified_v2.tar.gz`.
- Per-language verified files: `verified/cjk/{ja,ko,zh}-bn/{ja,ko,zh}_bn_verified.jsonl`.
- Category files: `verified/cjk/{ja,ko,zh}-bn/by_quality/{very_good,medium,rejected}/{ja,ko,zh}_bn.jsonl` and combined `verified/cjk/by_quality/{very_good,medium,rejected}/cjk_all.jsonl`.
- Report: `reports/cjk_verification_report.md` · Summary: `reports/cjk_verification_summary.json` · Progress: `reports/cjk_verification_progress.json`.

## 4. Synthetic MADLAD-3B ja→bn semantic verification (44,317 pairs, checked one-by-one)

| Category | Bengali | Pairs | Share |
|---|---|---:|---:|
| `very_good` | অত্যন্ত ভালো মানের | 18,283 | 41.26% |
| `medium` | মাঝারি | 19,706 | 44.47% |
| `rejected` | বাতিল | 6,328 | 14.28% |

- Source: cleaned MADLAD-400-3B synthetic ja→bn pairs (`kaggle/output-madlad-synth/madlad_synth_bn_clean.jsonl`), teacher `google/madlad400-3b-mt` (Apache-2.0), license tier `open`; target whitespace trimmed (leading-space artifact normalized).
- Method: pair-by-pair decision-model verification with `opencode/jev-1.13-free` + `openrouter/perplexity/pplx-decider-v1.3:free` ensemble where available (`pair-by-pair decision-model semantic verification (2-model ensemble where available, pplx-only fallback)`); calibrated on 200 human-audited ja→bn pairs.
- Verified file: `synthetic/ja-bn/synthetic_ja_bn_verified.jsonl` (original metadata preserved + `quality`, `quality_reason`, `quality_issues`, `quality_auto_flags`, `quality_confidence`, `quality_probs`, `quality_method`, `quality_models`).
- Category files: `synthetic/ja-bn/by_quality/{very_good,medium,rejected}/synthetic_ja_bn.jsonl`.
- Report: `reports/synthetic_verification_report.md` · Summary: `reports/synthetic_verification_summary.json` · Progress: `reports/synthetic_verification_progress.json`.
- Kept in a separate `synthetic/ja-bn/` tree (not merged into `by_language/ja-bn/`) to preserve provenance/license-tier separation from the public/attribution cleaned pool.

## 5. English→Bengali cleaned corpus semantic verification (7,752,001 pairs)

- **Deterministic pre-filter** (`scripts/filter_clean_en_bn.py`): 7,752,001 → **7,313,896** clean candidates, **438,105** auto-rejected, **3,465** auto-repaired (`reports/en_bn_prefilter_summary.json`).
- **GPU LaBSE scoring** (`scripts/score_en_bn_labse_gpu.py`): **7,313,896** scored (`high`: 3,108,391 | `borderline`: 2,568,964 | `low`: 1,636,541; `reports/en_bn_labse_summary.json`).
- **`en_bn_high` + `en_bn_borderline` (5,677,355 rows): complete** via `gemini-decision-2` Decisions on the free-tier multikey run (`verification_large/en-bn/decisions/prod`, 11,355/11,355 chunks). Merged into `verified/en-bn/by_quality/`: `very_good` **1,639,444** | `medium` **1,424,145** | `rejected` **2,613,766** (`by_quality/summary.json`).
- **`en_bn_low`** (1,636,541 rows): only the first **9,788** verified (`very_good`: 9,183 | `rejected`: 605; `reports/en_bn_low_verification_summary.json`); the rest is pending.
- **`en_bn_verified.jsonl`** currently holds only the old low-tier verified subset (9,183 rows), not the full merge.
- **AI-generated CJK chunks (113,300 rows): verified 22 Dec 2026** with `gemini-decision-2` (ja 103,300 = arena 101,301 + batches 1,999; ko 10,000). Merged verdicts: `very_good` **57,163** | `medium` **33,375** | `rejected` **21,262**; 1,500 ja rows remain pending (3 chunks hit free-tier 429). Inputs/manifest: `verification_large/cjk_unverified/`. The only remaining unverified chunk dump is `unverified_chunks/en_bn_borderline` (502,152), a stale pre-Decisions snapshot superseded by the prod decisions. See `unverified_chunks/manifest.json`.

## 6. Coverage notes

The 3,481 curated bn-ja pairs, 58,946 CJK→Bengali pairs, and 44,317 MADLAD-3B synthetic ja→bn pairs have complete one-by-one semantic verification. For the 7,752,001 `en-bn` rows, the LaBSE high+borderline tiers (5,677,355) are fully verified and merged into `by_quality/`; the low tier (1,636,541) is pending except for 9,788 rows.

## 7. Reproduce

```bash
python3 scripts/consolidate_clean_data.py
python3 scripts/auto_qa_curated.py
python3 scripts/finalize_curated_verification.py
python3 scripts/auto_qa_cjk.py
python3 scripts/finalize_cjk_verification.py
python3 scripts/write_cjk_report.py
python3 scripts/prepare_synthetic_verification.py
python3 scripts/finalize_synthetic_verification.py
python3 scripts/write_en_bn_report.py
python3 scripts/write_unified_readme.py
python3 scripts/verify_unified_structure.py
```

The curated semantic verdicts in `verification/verdicts/` were produced chunk-by-chunk (150 pairs
per chunk, 24 chunks). The CJK verdicts in `verification_large/cjk/verdicts/` were produced in
197 chunks (300 pairs each, last 146) and merged/validated by `finalize_cjk_verification.py`.
The en-bn verdicts in `verification_large/en-bn/verdicts/` are produced chunk-by-chunk by
`scripts/run_en_bn_verification.py` and merged/validated by `scripts/finalize_en_bn_verification.py`.
The synthetic MADLAD-3B ja→bn verdicts in `verification_large/synthetic/ja-bn/verdicts/` were
produced pair-by-pair via the decision-model ensemble and merged/validated by
`scripts/finalize_synthetic_verification.py`.
