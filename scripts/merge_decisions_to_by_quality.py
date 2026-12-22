#!/usr/bin/env python3
"""Merge Gemini Decisions chunk output back onto the original input rows.

Generic version of `organize_en_bn_verified.py`: works for any input JSONL and
direction. Each chunk file stores `line_index` plus the verdict fields, so the
original row is recovered from the input by position (`CHUNK_SIZE` rows per
chunk, shard path `shard_{idx // 1000:03d}/{input_key}_{idx:05d}.jsonl`).

Outputs `{out_dir}/{very_good,medium,rejected}/{input_key}.jsonl` with the
original fields plus `quality*`, `method` and `verified`, NFC-normalized with
precomposed Bengali nukta letters, and a `merge_summary.json`.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import unicodedata
from pathlib import Path

QUALITIES = ("very_good", "medium", "rejected")
WS_RE = re.compile(r"\s+")


def normalize(text: object) -> str:
    t = unicodedata.normalize("NFC", str(text or "")).strip()
    for old, new in (
        ("\u09a1\u09bc", "\u09dc"),
        ("\u09a2\u09bc", "\u09dd"),
        ("\u09af\u09bc", "\u09df"),
    ):
        t = t.replace(old, new)
    return WS_RE.sub(" ", t)


def chunk_path(base: Path, input_key: str, idx: int) -> Path:
    shard = f"shard_{idx // 1000:03d}"
    return base / input_key / shard / f"{input_key}_{idx:05d}.jsonl"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", dest="inputs", action="append", required=True)
    ap.add_argument("--decisions-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--chunk-size", type=int, default=500)
    ap.add_argument(
        "--missing-chunk-policy",
        choices=("error", "skip"),
        default="error",
        help="error: abort if a chunk file is missing; skip: drop those rows",
    )
    ap.add_argument("--limit", type=int, default=0, help="Optional row limit per input")
    args = ap.parse_args()

    counts: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    per_input: dict[str, dict] = {}
    cache_idx: int | None = None
    cache_recs: list[dict] = []

    def get_chunk(base: Path, input_key: str, idx: int, policy: str) -> list[dict] | None:
        nonlocal cache_idx, cache_recs
        if cache_idx == idx and cache_recs:
            return cache_recs
        p = chunk_path(base, input_key, idx)
        if not p.exists():
            if policy == "error":
                raise FileNotFoundError(f"missing decision chunk: {p}")
            cache_idx, cache_recs = idx, []
            return None
        cache_recs = [json.loads(line) for line in p.open(encoding="utf-8") if line.strip()]
        cache_idx = idx
        return cache_recs

    for input_path in map(Path, args.inputs):
        input_key = input_path.stem
        stats = collections.Counter()
        for q in QUALITIES:
            (args.out_dir / q).mkdir(parents=True, exist_ok=True)
        handles = {
            q: (args.out_dir / q / f"{input_key}.jsonl").open(
                "w", encoding="utf-8", buffering=1024 * 1024
            )
            for q in QUALITIES
        }
        with input_path.open(encoding="utf-8") as f:
            line_idx = -1
            for line in f:
                if not line.strip():
                    continue
                line_idx += 1
                if args.limit and line_idx >= args.limit:
                    break
                row = json.loads(line)
                cidx, pos = divmod(line_idx, args.chunk_size)
                recs = get_chunk(
                    args.decisions_dir, input_key, cidx, args.missing_chunk_policy
                )
                if recs is None or pos >= len(recs):
                    stats["skipped_missing"] += 1
                    continue
                rec = recs[pos]
                if rec.get("line_index") not in (None, line_idx):
                    raise ValueError(
                        f"line_index mismatch in {input_key} chunk {cidx}: "
                        f"{rec.get('line_index')} != {line_idx}"
                    )
                quality = rec.get("quality")
                if quality not in QUALITIES:
                    quality = "rejected"
                out = dict(row)
                out["source"] = normalize(row.get("source"))
                out["target"] = normalize(row.get("target"))
                out["quality"] = quality
                out["quality_reason"] = rec.get("reason")
                out["quality_issues"] = rec.get("flags") or []
                out["quality_confidence"] = rec.get("confidence")
                out["quality_probs"] = rec.get("probabilities")
                out["quality_label"] = rec.get("label")
                out["method"] = rec.get("method")
                out["verified"] = quality != "rejected"
                handles[quality].write(json.dumps(out, ensure_ascii=False) + "\n")
                counts[input_key][quality] += 1
                stats[quality] += 1
                stats["total"] += 1
                if stats["total"] % 500000 == 0:
                    print(f"  {input_key}: {stats['total']:,} rows", flush=True)
        per_input[input_key] = dict(stats)
        for h in handles.values():
            h.close()
        print(f"{input_key}: {dict(stats)}", flush=True)

    summary = {
        "decisions_dir": str(args.decisions_dir),
        "chunk_size": args.chunk_size,
        "missing_chunk_policy": args.missing_chunk_policy,
        "per_input": per_input,
        "by_quality": {
            key: {q: counts[key].get(q, 0) for q in QUALITIES} for key in counts
        },
    }
    (args.out_dir / "merge_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary["by_quality"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
