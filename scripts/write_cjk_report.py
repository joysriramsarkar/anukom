#!/usr/bin/env python3
"""Write CJK verification report and update manifest/README after final merge."""
from __future__ import annotations

import collections
import json
from pathlib import Path

ROOT = Path(".")
REPORTS = ROOT / "data/unified/reports"
VER_ROOT = ROOT / "data/unified/verified/cjk"


def main() -> None:
    progress = json.loads((REPORTS / "cjk_verification_progress.json").read_text(encoding="utf-8"))
    if not progress.get("complete"):
        raise SystemExit("CJK verification is not complete yet")
    counts = progress["counts"]
    total = progress["total"]
    percent = {q: round(counts.get(q, 0) / total * 100, 2) for q in ("very_good", "medium", "rejected")}

    # corpus breakdown from verified rows
    corpus_stats = collections.defaultdict(collections.Counter)
    for lang in ("ja", "ko", "zh"):
        p = VER_ROOT / f"{lang}-bn" / f"{lang}_bn_verified.jsonl"
        for line in p.open(encoding="utf-8"):
            r = json.loads(line)
            corpus_stats[r.get("corpus", "?")][r["quality"]] += 1
    corpus_rows = sorted(
        corpus_stats.items(), key=lambda kv: -sum(kv[1].values())
    )

    summary = {
        "total": total,
        "counts": counts,
        "percent": percent,
        "by_language": progress["by_language"],
        "by_corpus": {
            c: {q: d.get(q, 0) for q in ("very_good", "medium", "rejected")}
            for c, d in corpus_rows
        },
        "chunks": progress["total_chunks"],
        "chunk_size": 300,
        "errors": progress.get("errors", []),
    }
    (REPORTS / "cjk_verification_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    L = [
        "# CJK→Bengali cleaned corpus — semantic verification report",
        "",
        f"- Total pairs verified one-by-one: **{total:,}** (`ja-bn` 27,939 + `ko-bn` 12,240 + `zh-bn` 18,767)",
        f"- Categories: **very_good {counts.get('very_good',0):,}** ({percent['very_good']}%), "
        f"**medium {counts.get('medium',0):,}** ({percent['medium']}%), "
        f"**rejected {counts.get('rejected',0):,}** ({percent['rejected']}%)",
        f"- Chunks: **{progress['total_chunks']}** (300 pairs per chunk; last chunk 146 pairs), all validated against input ids/order.",
        "",
        "## Outputs",
        "",
        "- All verified rows with `quality`, `quality_reason`, `quality_issues`, `quality_auto_flags`:",
        "  `data/unified/verified/cjk/{ja,ko,zh}-bn/{ja,ko,zh}_bn_verified.jsonl` and `cjk_all_verified.jsonl`",
        "- Category files (per language): `data/unified/verified/cjk/{lang}-bn/by_quality/{very_good,medium,rejected}/{lang}_bn.jsonl`",
        "- Category files (combined): `data/unified/verified/cjk/by_quality/{very_good,medium,rejected}/cjk_all.jsonl`",
        "- Progress: `data/unified/reports/cjk_verification_progress.json`",
        "- Summary: `data/unified/reports/cjk_verification_summary.json`",
        "",
        "## By language",
        "",
        "| Language pair | Total verified | very_good | medium | rejected |",
        "|---|---:|---:|---:|---:|",
    ]
    for lang, info in progress["by_language"].items():
        c = info.get("counts", {})
        L.append(f"| `{lang}-bn` | {info['rows_verified']} | {c.get('very_good',0)} | {c.get('medium',0)} | {c.get('rejected',0)} |")
    L += [
        "",
        "## By source corpus",
        "",
        "| Corpus | Total | very_good | medium | rejected | rejected % |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for corp, d in corpus_rows:
        n = sum(d.values())
        L.append(f"| `{corp}` | {n} | {d.get('very_good',0)} | {d.get('medium',0)} | {d.get('rejected',0)} | {100*d.get('rejected',0)/max(n,1):.1f}% |")
    L += [
        "",
        "## Method",
        "",
        "- Every pair was judged individually in 197 chunks (300 rows each) against the rubric in",
        "  `data/unified/verification_large/cjk/INSTRUCTIONS.md`:",
        "  `very_good` = full meaning preserved, fluent natural Bengali, no omission/addition/error;",
        "  `medium` = core meaning preserved but minor non-fatal nuance/fluency/register issues;",
        "  `rejected` = meaning changed/mistranslated, wrong number/name/negation, significant omission/addition,",
        "  unreadable, repetition, or script/foreign-language contamination.",
        "- Deterministic QA (`scripts/auto_qa_cjk.py`) produced diagnostic flags for script, foreign-language,",
        "  number-glyph, quote-balance, whitespace anomalies. These are retained in `quality_auto_flags` and are",
        "  not used as automatic overrides because legitimate quoted names/symbols occur in this pool.",
        "- `scripts/finalize_cjk_verification.py` validates every verdict file against its chunk (line count, id order,",
        "  duplicate ids) before merging; the final merge reported no errors.",
    ]
    (REPORTS / "cjk_verification_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    manifest_path = REPORTS / "consolidation_manifest.json"
    if manifest_path.exists():
        man = json.loads(manifest_path.read_text(encoding="utf-8"))
        man["semantic_verification_cjk"] = {
            "scope": "CJK→Bengali cleaned corpus (ja-bn + ko-bn + zh-bn)",
            "total": total,
            "counts": counts,
            "percent": percent,
            "by_language": progress["by_language"],
            "report": "data/unified/reports/cjk_verification_report.md",
            "summary": "data/unified/reports/cjk_verification_summary.json",
            "outputs_root": "data/unified/verified/cjk/",
            "complete": True,
        }
        manifest_path.write_text(
            json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps({"total": total, "counts": counts, "percent": percent}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
