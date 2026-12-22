#!/usr/bin/env python3
"""Build a content-hash index of already completed legacy en→bn verdicts.

The legacy Gemma-4-31B run verified canonical rows 0..N-1 of
`data/unified/by_language/en-bn/en_bn.jsonl` and stored one JSONL verdict
line per row keyed by global `row_index`. The filtered LaBSE splits
(`en_bn_labse_high.jsonl`, `en_bn_labse_borderline.jsonl`) preserve row
content (id/source/target), so verdicts can be matched across files with
`blake2b(id \x1f source \x1f target, digest_size=16)`.

Output binary record format (little-endian):
    16s  blake2b digest
    I    canonical global row_index (uint32)
    B    quality code (0=very_good, 1=medium, 2=rejected)
    H    reason length in bytes (uint16)
    ...  reason UTF-8 bytes

Consumed by `verify_en_bn_decisions.py --legacy-index`.
"""
from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import json
import struct
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_VERDICTS = ROOT / "data/unified/verification_large/en-bn/verdicts"
DEFAULT_CANONICAL = ROOT / "data/unified/by_language/en-bn/en_bn.jsonl"
DEFAULT_OUTPUT = ROOT / "data/unified/verification_large/en-bn/decisions/legacy_verdict_index.bin"
DEFAULT_SUMMARY = ROOT / "data/unified/reports/en_bn_legacy_index_summary.json"
QUALITY_CODES = {"very_good": 0, "medium": 1, "rejected": 2}


def row_hash(obj: dict) -> bytes:
    return hashlib.blake2b(
        (
            str(obj.get("id", ""))
            + "\x1f"
            + str(obj.get("source", ""))
            + "\x1f"
            + str(obj.get("target", ""))
        ).encode("utf-8"),
        digest_size=16,
    ).digest()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verdicts-dir", type=Path, default=DEFAULT_VERDICTS)
    ap.add_argument("--canonical", type=Path, default=DEFAULT_CANONICAL)
    ap.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    ap.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    args = ap.parse_args()

    t0 = time.time()
    files = sorted(glob.glob(str(args.verdicts_dir / "shard_*" / "*.jsonl")))
    if not files:
        raise SystemExit(f"no verdict files under {args.verdicts_dir}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.output.with_suffix(args.output.suffix + ".tmp")

    quality_counts = collections.Counter()
    verdict_rows = 0
    duplicates = 0
    seen_hashes: set[bytes] = set()
    max_row_index = -1
    mismatched_ids = 0

    with args.canonical.open(encoding="utf-8") as cf, tmp.open("wb") as out:
        canon_idx = -1
        canon_line = ""
        for fp in files:
            with open(fp, encoding="utf-8") as vf:
                for line in vf:
                    if not line.strip():
                        continue
                    v = json.loads(line)
                    row_index = int(v["row_index"])
                    quality = str(v["quality"])
                    if quality not in QUALITY_CODES:
                        raise ValueError(f"{fp}: bad quality {quality!r}")
                    if row_index < 0:
                        raise ValueError(f"{fp}: negative row_index {row_index}")
                    # Advance canonical stream to row_index.
                    while canon_idx < row_index:
                        canon_line = cf.readline()
                        if not canon_line:
                            raise ValueError(
                                f"canonical ended before row_index {row_index}"
                            )
                        canon_idx += 1
                    row = json.loads(canon_line)
                    if str(row.get("id")) != str(v.get("id")):
                        mismatched_ids += 1
                    h = row_hash(row)
                    reason = str(v.get("reason", "")).encode("utf-8")
                    if len(reason) > 65535:
                        reason = reason[:65535]
                    out.write(h)
                    out.write(
                        struct.pack(
                            "<IBH",
                            row_index,
                            QUALITY_CODES[quality],
                            len(reason),
                        )
                    )
                    out.write(reason)
                    verdict_rows += 1
                    quality_counts[quality] += 1
                    max_row_index = max(max_row_index, row_index)
                    if h in seen_hashes:
                        duplicates += 1
                    else:
                        seen_hashes.add(h)
    tmp.replace(args.output)

    summary = {
        "built_epoch": int(time.time()),
        "elapsed_s": round(time.time() - t0, 2),
        "verdict_files": len(files),
        "canonical": str(args.canonical.relative_to(ROOT)),
        "verdict_rows": verdict_rows,
        "max_row_index": max_row_index,
        "unique_hashes": len(seen_hashes),
        "duplicate_hash_rows": duplicates,
        "mismatched_ids": mismatched_ids,
        "quality_counts": dict(quality_counts),
        "output": str(args.output.relative_to(ROOT)),
        "output_bytes": args.output.stat().st_size,
        "format": "16s hash || <IBH row_index,quality_code,reason_len> || reason utf-8",
        "quality_codes": QUALITY_CODES,
    }
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
