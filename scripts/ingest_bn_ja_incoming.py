#!/usr/bin/env python3
"""Ingest a new AI-generated Bengali-Japanese batch into the unified corpus.

Reads every ``*.json`` in the source folder (list of rows or ``{items: [...]}``),
normalizes rows to ``{id, orig_id, batch, category, source (ja), target (bn), ...}``,
drops exact duplicates (within the batch and against the already verified
curated corpus), runs the same deterministic QA checks used for the curated set,
and writes an *incoming* (unverified) tree:

  data/unified/curated/ja-bn/incoming/arena_claude/arena_claude_bn_ja.jsonl
  data/unified/curated/ja-bn/incoming/arena_claude/auto_flags.jsonl
  data/unified/curated/ja-bn/incoming/arena_claude/summary.json

Rows are NOT merged into ``curated_ja_bn.jsonl``: that file is reserved for
semantically verified pairs. These rows are AI-generated with an unknown
license, so they stay in the research tier until verified.

Usage:
  python scripts/ingest_bn_ja_incoming.py \
      --source-dir "data/good quality/এরিনা (ক্লড) বা-জা ডেটা" \
      --name arena_claude
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import statistics
from pathlib import Path

from _bn_numbers import numbers as _numbers

CURATED = Path("data/unified/curated/ja-bn/curated_ja_bn.jsonl")
OUT_ROOT = Path("data/unified/curated/ja-bn/incoming")

JA_CHAR = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
BN_CHAR = re.compile(r"[\u0980-\u09ff]")
FOREIGN = {
    "hangul": re.compile(r"[\uac00-\ud7af]"),
    "arabic": re.compile(r"[\u0600-\u06ff]"),
    "cyrillic": re.compile(r"[\u0400-\u04ff]"),
    "devanagari": re.compile(r"[\u0900-\u0963\u0966-\u097f]"),
    "thai": re.compile(r"[\u0e00-\u0e7f]"),
    "greek": re.compile(r"[\u0370-\u03ff]"),
    "hebrew": re.compile(r"[\u0590-\u05ff]"),
}


def script_ratio(s: str, pat: re.Pattern[str]) -> float:
    ns = "".join(s.split())
    return len(pat.findall(ns)) / max(len(ns), 1) if ns else 0.0


def check_pair(bn: str, ja: str) -> list[str]:
    flags = []
    if script_ratio(ja, JA_CHAR) < 0.30:
        flags.append("low_ja_script")
    if script_ratio(bn, BN_CHAR) < 0.50:
        flags.append("low_bn_script")
    for name, pat in FOREIGN.items():
        if pat.search(bn) or pat.search(ja):
            flags.append(f"foreign_{name}")
    if "\n" in bn or "\n" in ja or "\r" in bn or "\r" in ja:
        flags.append("newline")
    if bn != bn.strip() or ja != ja.strip() or "  " in bn or "  " in ja:
        flags.append("extra_whitespace")
    ratio = len(ja) / max(len(bn), 1)
    if ratio < 0.30 or ratio > 0.90:
        flags.append("extreme_length_ratio")
    if _numbers(bn) != _numbers(ja):
        flags.append("digit_number_mismatch")
    for a, b in [("「", "」"), ("『", "』"), ("“", "”"), ("(", ")"), ("（", "）")]:
        if ja.count(a) != ja.count(b) or bn.count(a) != bn.count(b):
            flags.append("unbalanced_quotes")
            break
    return flags


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-dir", required=True)
    ap.add_argument("--name", default="arena_claude")
    ap.add_argument("--provenance", default="ai:arena-claude")
    args = ap.parse_args()

    src_dir = Path(args.source_dir)
    out_dir = OUT_ROOT / args.name
    out_dir.mkdir(parents=True, exist_ok=True)

    existing = set()
    if CURATED.exists():
        for line in CURATED.open(encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                existing.add((r["source"].strip(), r["target"].strip()))

    files = sorted(p for p in src_dir.glob("*.json"))
    seen: set[tuple[str, str]] = set()
    rows_out: list[dict] = []
    flags_out: list[dict] = []
    flag_counts: collections.Counter[str] = collections.Counter()
    stats = {
        "source_files": len(files),
        "raw_rows": 0,
        "empty_rows": 0,
        "duplicate_within_batch": 0,
        "duplicate_of_verified_curated": 0,
        "kept": 0,
        "per_file": {},
    }

    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        items = data["items"] if isinstance(data, dict) else data
        kept_f = 0
        for i, r in enumerate(items):
            stats["raw_rows"] += 1
            bn = str(r.get("bn", "")).strip()
            ja = str(r.get("ja", "")).strip()
            if not bn or not ja:
                stats["empty_rows"] += 1
                continue
            key = (ja, bn)
            if key in seen:
                stats["duplicate_within_batch"] += 1
                continue
            if key in existing:
                stats["duplicate_of_verified_curated"] += 1
                continue
            seen.add(key)
            rid = f"arena-{path.stem}-{i:05d}"
            row = {
                "id": rid,
                "orig_id": r.get("id"),
                "batch": path.name,
                "category": r.get("category"),
                "source": ja,
                "target": bn,
                "provenance": args.provenance,
                "license": "unknown (AI-generated)",
                "license_tier": "research",
                "verified": False,
            }
            if "original" in r:
                row["original"] = r["original"]
                row["original_lang"] = r.get("source_lang")
            flags = check_pair(bn, ja)
            if flags:
                flags_out.append({"id": rid, "flags": flags})
                for f in flags:
                    flag_counts[f] += 1
            rows_out.append(row)
            kept_f += 1
        stats["per_file"][path.name] = {"raw": len(items), "kept": kept_f}

    stats["kept"] = len(rows_out)
    stats["flagged_rows"] = len(flags_out)
    stats["flag_counts"] = dict(flag_counts.most_common())
    stats["source_dir"] = str(src_dir)
    stats["output"] = str(out_dir / f"{args.name}_bn_ja.jsonl")

    data_path = out_dir / f"{args.name}_bn_ja.jsonl"
    with data_path.open("w", encoding="utf-8") as f:
        for r in rows_out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (out_dir / "auto_flags.jsonl").open("w", encoding="utf-8") as f:
        for r in flags_out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out_dir / "summary.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: stats[k] for k in ("raw_rows", "kept", "duplicate_within_batch",
                                           "duplicate_of_verified_curated", "flagged_rows")},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
