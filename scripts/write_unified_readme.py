#!/usr/bin/env python3
"""Write data/unified/README.md from manifests and verification summaries."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UNI = ROOT / "data/unified"
QUALITIES = ("very_good", "medium", "rejected")


def load_json(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def main() -> None:
    m = json.loads((UNI / "reports/consolidation_manifest.json").read_text(encoding="utf-8"))
    vs = json.loads((UNI / "reports/curated_verification_summary.json").read_text(encoding="utf-8"))
    counts = m["canonical_by_language"]["counts"]
    vc = vs["counts"]
    vp = vs["percent"]

    cjk = load_json(UNI / "reports/cjk_verification_progress.json")
    cjk_done = bool(cjk and cjk.get("complete"))
    if cjk_done:
        cc = cjk["counts"]
        cp = {
            q: round(cc.get(q, 0) / cjk["total"] * 100, 2) for q in QUALITIES
        }
        cjk_section = f"""## 3. CJK cleaned corpus semantic verification ({cjk['total']:,} pairs, checked one-by-one)

| Category | Bengali | Pairs | Share |
|---|---|---:|---:|
| `very_good` | অত্যন্ত ভালো মানের | {cc.get('very_good', 0):,} | {cp['very_good']}% |
| `medium` | মাঝারি | {cc.get('medium', 0):,} | {cp['medium']}% |
| `rejected` | বাতিল | {cc.get('rejected', 0):,} | {cp['rejected']}% |

- By language: `ja-bn` {cjk['by_language']['ja']['rows_verified']:,} rows, `ko-bn` {cjk['by_language']['ko']['rows_verified']:,}, `zh-bn` {cjk['by_language']['zh']['rows_verified']:,} (197 chunks of 300, last 146; all validated against input ids/order, 0 errors).
- Per-language verified files: `verified/cjk/{{ja,ko,zh}}-bn/{{ja,ko,zh}}_bn_verified.jsonl` (original row metadata preserved + `quality`, `quality_reason`, `quality_issues`, `quality_auto_flags`).
- Category files: `verified/cjk/{{ja,ko,zh}}-bn/by_quality/{{very_good,medium,rejected}}/{{ja,ko,zh}}_bn.jsonl` and combined `verified/cjk/by_quality/{{very_good,medium,rejected}}/cjk_all.jsonl`.
- Report: `reports/cjk_verification_report.md` · Summary: `reports/cjk_verification_summary.json` · Progress: `reports/cjk_verification_progress.json`.
- Note: `WikiMatrix` has the highest rejection rate in this pool; see report by-corpus table.
"""
    else:
        cjk_section = "## 3. CJK cleaned corpus semantic verification\n\nNot complete yet.\n"

    synth = load_json(UNI / "reports/synthetic_verification_progress.json")
    synth_done = bool(synth and synth.get("complete"))
    if synth_done:
        sc = synth["counts"]
        sp = {q: round(sc.get(q, 0) / synth["total"] * 100, 2) for q in QUALITIES}
        synth_section = f"""## 4. Synthetic MADLAD-3B ja→bn semantic verification ({synth['total']:,} pairs, checked one-by-one)

| Category | Bengali | Pairs | Share |
|---|---|---:|---:|
| `very_good` | অত্যন্ত ভালো মানের | {sc.get('very_good', 0):,} | {sp['very_good']}% |
| `medium` | মাঝারি | {sc.get('medium', 0):,} | {sp['medium']}% |
| `rejected` | বাতিল | {sc.get('rejected', 0):,} | {sp['rejected']}% |

- Source: cleaned MADLAD-400-3B synthetic ja→bn pairs (`kaggle/output-madlad-synth/madlad_synth_bn_clean.jsonl`), teacher `google/madlad400-3b-mt` (Apache-2.0), license tier `open`; target whitespace trimmed (leading-space artifact normalized).
- Method: pair-by-pair decision-model verification with `opencode/jev-1.13-free` + `openrouter/perplexity/pplx-decider-v1.3:free` ensemble where available (`{synth.get('method', '')}`); calibrated on 200 human-audited ja→bn pairs.
- Verified file: `synthetic/ja-bn/synthetic_ja_bn_verified.jsonl` (original metadata preserved + `quality`, `quality_reason`, `quality_issues`, `quality_auto_flags`, `quality_confidence`, `quality_probs`, `quality_method`, `quality_models`).
- Category files: `synthetic/ja-bn/by_quality/{{very_good,medium,rejected}}/synthetic_ja_bn.jsonl`.
- Report: `reports/synthetic_verification_report.md` · Summary: `reports/synthetic_verification_summary.json` · Progress: `reports/synthetic_verification_progress.json`.
- Kept in a separate `synthetic/ja-bn/` tree (not merged into `by_language/ja-bn/`) to preserve provenance/license-tier separation from the public/attribution cleaned pool.
"""
    else:
        synth_section = "## 4. Synthetic MADLAD-3B ja→bn semantic verification\n\nNot complete yet.\n"

    en_bn = load_json(UNI / "reports/en_bn_verification_progress.json")
    en_bn_done = bool(
        en_bn
        and en_bn.get("complete")
        and en_bn.get("validated_and_finalized")
        and not en_bn.get("errors")
    )
    if en_bn_done:
        ec = {q: int(en_bn["counts"].get(q, 0)) for q in QUALITIES}
        ep = {q: round(ec[q] / en_bn["total"] * 100, 2) for q in QUALITIES}
        en_bn_section = f"""## 5. English→Bengali cleaned corpus semantic verification ({en_bn['total']:,} pairs, checked one-by-one)

| Category | Bengali | Pairs | Share |
|---|---|---:|---:|
| `very_good` | অত্যন্ত ভালো মানের | {ec['very_good']:,} | {ep['very_good']}% |
| `medium` | মাঝারি | {ec['medium']:,} | {ep['medium']}% |
| `rejected` | বাতিল | {ec['rejected']:,} | {ep['rejected']}% |

- Model: `{en_bn.get('model', '')}`; prompt schema: `{en_bn.get('prompt_version', '')}`; {en_bn['total_chunks']:,} chunks of {en_bn['chunk_size']} rows (sub-batch size {en_bn.get('sub_batch')}).
- Keyed by 0-based global `row_index` in the canonical file (the corpus contains 94 duplicate original `id` values, so raw `id` is not unique; verdict files also carry original `id`).
- Verified file: `verified/en-bn/en_bn_verified.jsonl` (original row metadata preserved + `quality`, `quality_reason`, `quality_issues`, `quality_auto_flags`).
- Category files: `verified/en-bn/by_quality/{{very_good,medium,rejected}}/en_bn.jsonl`.
- Report: `reports/en_bn_verification_report.md` · Summary: `reports/en_bn_verification_summary.json` · Progress: `reports/en_bn_verification_progress.json`.
- Per-chunk verdicts and instructions: `verification_large/en-bn/verdicts/`, `verification_large/en-bn/INSTRUCTIONS.md`; all chunks validated against input order/ids with 0 errors.
"""
        coverage_note = (
            "All cleaned parallel corpora in `by_language/` have full one-by-one semantic verification: "
            f"`en-bn` {counts.get('en-bn', 0):,} + CJK {sum(counts.get(x, 0) for x in ('ja-bn','ko-bn','zh-bn')):,} "
            f"= {sum(counts.get(x, 0) for x in ('en-bn','ja-bn','ko-bn','zh-bn')):,} pairs. "
            f"The separate curated bn-ja tree has its own semantic verification ({m['total_curated_ja_bn_pairs']:,} pairs), "
            f"and the synthetic MADLAD-3B ja→bn tree has its own semantic verification ({synth['total'] if synth_done else 0:,} pairs)."
        )
    else:
        ed = en_bn or {}
        if ed:
            progress_line = (
                f"In progress: {ed.get('completed_rows', 0):,}/{ed.get('total', counts.get('en-bn', 0)):,} rows "
                f"verified in {ed.get('completed_chunks', 0):,}/{ed.get('total_chunks', 0):,} chunks; "
                f"see `reports/en_bn_verification_progress.json`."
            )
        else:
            progress_line = "Verification has not started yet."
        en_bn_section = (
            "## 5. English→Bengali cleaned corpus semantic verification "
            f"({counts.get('en-bn', 0):,} pairs, checked one-by-one)\n\n"
            "In progress — not complete yet.\n\n"
            f"- {progress_line}\n"
            "- Pipeline: `scripts/run_en_bn_verification.py` → per-chunk verdicts in "
            "`verification_large/en-bn/verdicts/` → `scripts/finalize_en_bn_verification.py` → "
            "`scripts/write_en_bn_report.py`.\n"
            "- Outputs will be written to `verified/en-bn/en_bn_verified.jsonl` and "
            "`verified/en-bn/by_quality/{very_good,medium,rejected}/en_bn.jsonl`.\n"
        )
        coverage_note = (
            "The 3,481 curated bn-ja pairs, 58,946 CJK→Bengali pairs, and 44,317 MADLAD-3B synthetic "
            "ja→bn pairs have complete one-by-one semantic verification. Full semantic review of the "
            "7,752,001 `en-bn` rows is in progress; no final `en-bn` verified/category files are reported "
            "as complete until all rows are validated and merged."
        )

    readme = f"""# Anukom — Unified cleaned data

Consolidated by `scripts/consolidate_clean_data.py`.

## 1. Folder structure

| Path | Content | Pairs |
|---|---|---:|
| `by_language/en-bn/en_bn.jsonl` | canonical unique cleaned en→bn (opus + samanantar + bpcc + residual release/balanced) | {counts.get('en-bn', 0):,} |
| `by_language/ja-bn/ja_bn.jsonl` | canonical unique cleaned ja→bn (OPUS/etc., whitened align_score ≥ 0.20) | {counts.get('ja-bn', 0):,} |
| `by_language/ko-bn/ko_bn.jsonl` | canonical unique cleaned ko→bn | {counts.get('ko-bn', 0):,} |
| `by_language/zh-bn/zh_bn.jsonl` | canonical unique cleaned zh→bn | {counts.get('zh-bn', 0):,} |
| `curated/ja-bn/curated_ja_bn.jsonl` | merged curated bn-ja good-quality pairs (v2 + all new batches), canonical ids 1..{m['total_curated_ja_bn_pairs']}, with verification fields | {m['total_curated_ja_bn_pairs']:,} |
| `curated/ja-bn/original_batches/` | hardlinks to original `data/good quality/*.json` source batches (including the new uncleaned ones) | — |
| `curated/ja-bn/by_quality/very_good/curated_ja_bn.jsonl` | অত্যন্ত ভালো মানের curated জোড়া | {vc.get('very_good', 0):,} |
| `curated/ja-bn/by_quality/medium/curated_ja_bn.jsonl` | মাঝারি মানের curated জোড়া | {vc.get('medium', 0):,} |
| `curated/ja-bn/by_quality/rejected/curated_ja_bn.jsonl` | বাতিল curated জোড়া | {vc.get('rejected', 0):,} |
| `synthetic/ja-bn/synthetic_ja_bn_verified.jsonl` | MADLAD-3B synthetic ja→bn (verified, license tier `open`) | {synth['total'] if synth_done else 0:,} |
| `synthetic/ja-bn/by_quality/very_good/synthetic_ja_bn.jsonl` | অত্যন্ত ভালো মানের synthetic জোড়া | {synth['counts'].get('very_good', 0) if synth_done else 0:,} |
| `synthetic/ja-bn/by_quality/medium/synthetic_ja_bn.jsonl` | মাঝারি মানের synthetic জোড়া | {synth['counts'].get('medium', 0) if synth_done else 0:,} |
| `synthetic/ja-bn/by_quality/rejected/synthetic_ja_bn.jsonl` | বাতিল synthetic জোড়া | {synth['counts'].get('rejected', 0) if synth_done else 0:,} |
| `snapshots/` | hardlinks to all cleaned mixes / subset snapshots / cleaned shards on disk | — |
| `reports/` | manifests, verification reports and auto-checks summaries | — |
| `verification/`, `verification_large/` | chunks, per-chunk semantic verdicts, progress and auto-QA flags | — |

Canonical cleaned total: **{m['total_canonical_cleaned_pairs']:,}** pairs across 4 language pairs.
Curated bn-ja total: **{m['total_curated_ja_bn_pairs']:,}** pairs
({m['curated_ja_bn']['new_rows_added']} new pairs added from {len(m['curated_ja_bn']['new_files'])} new files;
{m['curated_ja_bn']['dropped_exact_duplicates']} exact duplicates skipped;
{len(m['curated_ja_bn']['resolved_orig_id_conflicts'])} original-ID collisions resolved by fresh canonical IDs while preserving `orig_id` and `source_file`).

## 2. Curated bn-ja semantic verification (3,481 pairs, checked one-by-one)

| Category | Bengali | Pairs | Share |
|---|---|---:|---:|
| `very_good` | অত্যন্ত ভালো মানের | {vc.get('very_good', 0):,} | {vp.get('very_good', 0)}% |
| `medium` | মাঝারি | {vc.get('medium', 0):,} | {vp.get('medium', 0)}% |
| `rejected` | বাতিল | {vc.get('rejected', 0):,} | {vp.get('rejected', 0)}% |

- Full report: `reports/curated_verification_report.md`
- Machine summary: `reports/curated_verification_summary.json`
- Deterministic QA: `verification/auto_checks_summary.json`, `verification/auto_flags.jsonl`
- Every canonical row has `quality`, `quality_reason`, `quality_issues`, `quality_auto_flags`.
- The three category files are mutually exclusive and cover all {m['total_curated_ja_bn_pairs']:,} curated pairs exactly once.

{cjk_section}
{synth_section}
{en_bn_section}
## 6. Coverage notes

{coverage_note}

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
"""
    (UNI / "README.md").write_text(readme, encoding="utf-8")
    print("wrote", UNI / "README.md")


if __name__ == "__main__":
    main()
