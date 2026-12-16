#!/usr/bin/env python3
"""Write the English→Bengali verification report and update manifest after final merge."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "data/unified/reports"
VER_ROOT = ROOT / "data/unified/verified/en-bn"
QUALITIES = ("very_good", "medium", "rejected")


def main() -> None:
    progress_path = REPORTS / "en_bn_verification_progress.json"
    progress = json.loads(progress_path.read_text(encoding="utf-8"))
    if not (
        progress.get("complete")
        and progress.get("validated_and_finalized")
        and not progress.get("errors")
    ):
        raise SystemExit("en-bn verification is not complete/finalized yet")
    counts = {q: int(progress["counts"].get(q, 0)) for q in QUALITIES}
    total = int(progress["total"])
    if sum(counts.values()) != total:
        raise SystemExit(
            f"counts sum {sum(counts.values())} != total {total}"
        )
    percent = {
        q: round(counts[q] / max(total, 1) * 100, 2) for q in QUALITIES
    }
    by_corpus = progress.get("by_corpus", {})
    chunk_size = int(progress.get("chunk_size", 100))
    total_chunks = int(progress.get("total_chunks", 0))
    model = progress.get("model", "google/gemma-4-31b-it")
    prompt_version = progress.get("prompt_version", "en-bn-compact-v1")
    sub_batch = progress.get("sub_batch")
    history_path = ROOT / "data/unified/verification_large/en-bn/.runtime/model_history.json"
    model_history = []
    if history_path.exists():
        try:
            model_history = json.loads(history_path.read_text(encoding="utf-8"))
        except Exception:
            model_history = []

    summary = {
        "total": total,
        "counts": counts,
        "percent": percent,
        "by_corpus": {
            c: {q: int(d.get(q, 0)) for q in QUALITIES}
            for c, d in by_corpus.items()
        },
        "chunks": total_chunks,
        "chunk_size": chunk_size,
        "sub_batch": sub_batch,
        "model": model,
        "model_history": model_history,
        "prompt_version": prompt_version,
        "duplicate_original_ids": 94,
        "verification_key": "0-based global row_index",
        "errors": progress.get("errors", []),
        "complete": True,
        "verified_output": "data/unified/verified/en-bn/en_bn_verified.jsonl",
        "category_outputs": {
            q: f"data/unified/verified/en-bn/by_quality/{q}/en_bn.jsonl"
            for q in QUALITIES
        },
    }
    (REPORTS / "en_bn_verification_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# English→Bengali cleaned corpus — semantic verification report",
        "",
        f"- Total pairs verified one-by-one: **{total:,}** (`en-bn`)",
        f"- Categories: **very_good {counts['very_good']:,}** ({percent['very_good']}%), "
        f"**medium {counts['medium']:,}** ({percent['medium']}%), "
        f"**rejected {counts['rejected']:,}** ({percent['rejected']}%)",
        f"- Chunks: **{total_chunks:,}** ({chunk_size} pairs per verdict chunk; "
        + (f"{sub_batch} pairs per model prompt; " if sub_batch else "")
        + "all chunks validated against input order and ids).",
        f"- Model: `{model}`; prompt schema: `{prompt_version}`.",
        *(
            ["- Model history: " + "; ".join(
                f"`{h.get('model','?')}` ({h.get('chunks','?')} chunks / {h.get('rows','?')} rows; {h.get('note','')})"
                for h in model_history
            )]
            if model_history else []
        ),
        "- Verification key: 0-based global `row_index` in the canonical file "
        "(the corpus contains 94 duplicate original `id` values, so raw `id` is "
        "not unique; verdict files also carry the original `id`).",
        "",
        "## Outputs",
        "",
        "- All verified rows with `quality`, `quality_reason`, `quality_issues`, "
        "`quality_auto_flags`:",
        "  `data/unified/verified/en-bn/en_bn_verified.jsonl`",
        "- Category files:",
        "  `data/unified/verified/en-bn/by_quality/{very_good,medium,rejected}/en_bn.jsonl`",
        "- Progress: `data/unified/reports/en_bn_verification_progress.json`",
        "- Summary: `data/unified/reports/en_bn_verification_summary.json`",
        "- Per-chunk verdict files: "
        "`data/unified/verification_large/en-bn/verdicts/shard_XXX/en_XXXXX.jsonl`",
        "- Chunk index and runtime instructions: "
        "`data/unified/verification_large/en-bn/{chunk_index.json,INSTRUCTIONS.md}`",
        "",
        "## By source corpus",
        "",
        "| Corpus | Total | very_good | medium | rejected | rejected % |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for corpus, d in sorted(
        by_corpus.items(), key=lambda kv: -sum(int(x) for x in kv[1].values())
    ):
        n = sum(int(d.get(q, 0)) for q in QUALITIES)
        rc = int(d.get("rejected", 0))
        lines.append(
            f"| `{corpus}` | {n:,} | {int(d.get('very_good',0)):,} | "
            f"{int(d.get('medium',0)):,} | {rc:,} | {100*rc/max(n,1):.1f}% |"
        )
    lines += [
        "",
        "## Method",
        "",
        "- Every pair was judged individually in small sub-batches with the rubric in",
        "  `data/unified/verification_large/en-bn/INSTRUCTIONS.md`:",
        "  `very_good` = full meaning preserved, fluent natural Bengali, no omission/addition/error;",
        "  `medium` = core meaning preserved but minor non-fatal nuance/fluency/register issues;",
        "  `rejected` = meaning changed/mistranslated, wrong number/name/negation, significant omission/addition,",
        "  unreadable, repetition, or script/foreign-language contamination.",
        "- `scripts/run_en_bn_verification.py` processes fixed-size row chunks from a byte-offset index,",
        "  calls the local OpenCode HTTP server's stateless generation endpoint with an explicit model reference,",
        "  parses compact line verdicts, validates completeness, re-prompts missing rows in repair rounds,",
        "  and atomically writes resumable per-chunk verdict files.",
        "- `scripts/finalize_en_bn_verification.py` streams every canonical row alongside its chunk verdicts and",
        "  validates exact row counts, global `row_index` continuity, original `id` match, quality label, and",
        "  reason/issues schema before atomically merging verified and per-quality outputs; the final merge",
        "  reported no validation errors.",
    ]
    (REPORTS / "en_bn_verification_report.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )

    manifest_path = REPORTS / "consolidation_manifest.json"
    if manifest_path.exists():
        man = json.loads(manifest_path.read_text(encoding="utf-8"))
        man["semantic_verification_en_bn"] = {
            "scope": "English→Bengali cleaned corpus (en-bn)",
            "total": total,
            "counts": counts,
            "percent": percent,
            "by_corpus": summary["by_corpus"],
            "chunks": total_chunks,
            "chunk_size": chunk_size,
            "sub_batch": sub_batch,
            "model": model,
            "model_history": model_history,
            "prompt_version": prompt_version,
            "duplicate_original_ids": 94,
            "verification_key": "0-based global row_index",
            "report": "data/unified/reports/en_bn_verification_report.md",
            "summary": "data/unified/reports/en_bn_verification_summary.json",
            "outputs_root": "data/unified/verified/en-bn/",
            "complete": True,
        }
        manifest_path.write_text(
            json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(
        json.dumps(
            {"total": total, "counts": counts, "percent": percent},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
