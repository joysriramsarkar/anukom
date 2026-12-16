# MADLAD-3B synthetic ja→bn — semantic verification report

- Source: `kaggle/output-madlad-synth/madlad_synth_bn_clean.jsonl` (44,317 pairs; cleaned MADLAD-400-3B synthetic output).
- Total verified one-by-one: **44,317** pairs; 45 chunks of 1,000 (last 317).
- Target whitespace normalized: leading/trailing whitespace stripped (27,490 rows in raw cleaned file had a leading-space artifact; matches canonical whitespace handling).
- Teacher: `google/madlad400-3b-mt` (Apache-2.0); provenance `synthetic:madlad400-3b-mt`; license tier `open`.

## Categories

| Category | Bengali | Pairs | Share |
|---|---|---:|---:|
| `very_good` | অত্যন্ত ভালো মানের | 18,283 | 41.26% |
| `medium` | মাঝারি | 19,706 | 44.47% |
| `rejected` | বাতিল | 6,328 | 14.28% |

## Method

- Each pair was judged individually against the rubric:
  `very_good` = full meaning preserved, fluent natural Bengali, no factual/number/entity/negation/nuance error;
  `medium` = core meaning preserved with only non-fatal issue (stiff/literal phrasing, small nuance loss, minor formatting/name issue);
  `rejected` = meaning changed/mistranslated, wrong number/entity/negation, significant omission/addition/hallucination, nonsense, foreign-script contamination, severe grammar or repetition.
- Decision models: `opencode/jev-1.13-free` + `openrouter/perplexity/pplx-decider-v1.3:free`.
- Model coverage: 626 rows judged by both models; 43,691 rows by pplx alone (jev free quota exhausted during the run; per-row raw model records retained).
- Label rule (calibrated on 200 stratified rows from the existing human-audited ja→bn semantic categories):
  - 2-model rows: reject if mean P(rejected) >= 0.70, or both models' argmax is rejected with mean P(rejected) >= 0.50.
  - pplx-only rows: reject if P(rejected) >= 0.60; otherwise very_good vs medium by probability.
  - Calibration: 2-model exact 3-way agreement 82.5%, reject precision/recall 0.94/0.94; pplx-only at 0.60 exact 80.5%, reject P/R 0.92/0.92.
- Deterministic auto-QA flags (`scripts/prepare_synthetic_verification.py`) are retained in `quality_auto_flags` as diagnostic only; they are not automatic overrides.

## Outputs

- Verified rows: `data/unified/synthetic/ja-bn/synthetic_ja_bn_verified.jsonl`
- Category files: `data/unified/synthetic/ja-bn/by_quality/{very_good,medium,rejected}/synthetic_ja_bn.jsonl`
- Verification workspace: `data/unified/verification_large/synthetic/ja-bn/`
  (`input.jsonl`, `chunks/`, `chunk_manifest.json`, `auto_flags.jsonl`, `auto_checks_summary.json`, `verdicts/verdicts.jsonl`, `INSTRUCTIONS.md`).
- Reports: `data/unified/reports/synthetic_verification_report.md`, `synthetic_verification_summary.json`, `synthetic_verification_progress.json`.

## Non-very_good issue tags

- `mistranslation`: 10,270
- `awkward`: 7,549
- `omission`: 4,736
- `name`: 1,872
- `addition`: 699
- `repetition`: 405
- `negation`: 370
- `number`: 111
- `foreign_script`: 20
- `grammar`: 2

## Validation

- Exact coverage: all 44,317 input ids have exactly one verdict; 0 missing/duplicate/unknown ids; 0 errors.
- Category files are mutually exclusive and together cover all 44,317 pairs exactly once.
- Placement note: these synthetic rows are kept in the separate `data/unified/synthetic/ja-bn/` tree rather than merged into `by_language/ja-bn/ja_bn.jsonl`, so the public/attribution cleaned pool (27,939 pairs) and its license-tier accounting remain unchanged; the synthetic pool is registered in `reports/consolidation_manifest.json`.
