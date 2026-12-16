#!/usr/bin/env python3
"""Validate and merge all English→Bengali chunk verdicts into final verified files.

This finalizer is streaming-friendly for the 7.75M-row corpus:
1. Verifies that every chunk verdict file exists.
2. Streams canonical input rows in order alongside chunk verdict files, validating
   exact row counts, global `row_index` continuity, original `id` equality, quality
   label, reason, and issues schema.
3. Writes verified rows and per-quality category files to temporary files; only
   atomically renames them into place if the full corpus validates with zero errors.
4. Updates `data/unified/reports/en_bn_verification_progress.json` with validated
   final counts and per-corpus breakdown.

Usage:
    python3 scripts/finalize_en_bn_verification.py
    python3 scripts/finalize_en_bn_verification.py --input ... --base ... --out-root ...
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = ROOT / "data/unified/by_language/en-bn/en_bn.jsonl"
DEFAULT_BASE = ROOT / "data/unified/verification_large/en-bn"
DEFAULT_OUT_ROOT = ROOT / "data/unified/verified/en-bn"
DEFAULT_PROGRESS = ROOT / "data/unified/reports/en_bn_verification_progress.json"
QUALITIES = ("very_good", "medium", "rejected")
VALID_QUALITIES = set(QUALITIES)


def verdict_path(verdicts_root: Path, chunk_idx: int) -> Path:
    return verdicts_root / f"shard_{chunk_idx // 1000:03d}" / f"en_{chunk_idx:05d}.jsonl"


def fail(errors: list[str], msg: str) -> None:
    errors.append(msg)


def cleanup_temps(paths: list[Path]) -> None:
    for p in paths:
        try:
            if p.exists():
                p.unlink()
        except Exception:
            pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--base", type=Path, default=DEFAULT_BASE)
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    parser.add_argument("--progress", type=Path, default=DEFAULT_PROGRESS)
    parser.add_argument(
        "--progress-live",
        action="store_true",
        help="Write lightweight live merge progress to stdout/JSON while validating",
    )
    args = parser.parse_args()

    input_path: Path = args.input
    base: Path = args.base
    out_root: Path = args.out_root
    progress_path: Path = args.progress
    if not base.is_absolute():
        base = ROOT / base
    if not out_root.is_absolute():
        out_root = ROOT / out_root
    if not progress_path.is_absolute():
        progress_path = ROOT / progress_path
    if not input_path.is_absolute():
        input_path = ROOT / input_path

    index_path = base / "chunk_index.json"
    if not index_path.exists():
        raise SystemExit(f"missing chunk index: {index_path}")
    index = json.loads(index_path.read_text(encoding="utf-8"))
    total_rows = int(index["total_rows"])
    chunk_size = int(index["chunk_size"])
    total_chunks = int(index["total_chunks"])
    offsets = index.get("offsets")
    if (
        chunk_size < 1
        or total_chunks != (total_rows + chunk_size - 1) // chunk_size
        or not isinstance(offsets, list)
        or len(offsets) != total_chunks
    ):
        raise SystemExit("invalid chunk_index.json geometry")
    if not input_path.exists():
        raise SystemExit(f"missing input file: {input_path}")
    verdicts_root = base / "verdicts"

    # Fast existence pass before doing heavy work.
    missing = []
    for idx in range(total_chunks):
        p = verdict_path(verdicts_root, idx)
        if not p.exists() or p.stat().st_size == 0:
            missing.append(idx)
            if len(missing) >= 20:
                break
    if missing:
        print(
            json.dumps(
                {
                    "error": "incomplete verification; missing verdict chunks",
                    "missing_count_at_least": len(missing),
                    "missing_chunks_sample": missing,
                    "total_chunks": total_chunks,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        raise SystemExit(1)

    out_root.mkdir(parents=True, exist_ok=True)
    for q in QUALITIES:
        (out_root / "by_quality" / q).mkdir(parents=True, exist_ok=True)

    pid = os.getpid()
    verified_final = out_root / "en_bn_verified.jsonl"
    verified_tmp = out_root / f".en_bn_verified.jsonl.tmp.{pid}"
    cat_tmp: dict[str, Path] = {}
    cat_final: dict[str, Path] = {}
    for q in QUALITIES:
        final = out_root / "by_quality" / q / "en_bn.jsonl"
        cat_final[q] = final
        cat_tmp[q] = out_root / "by_quality" / q / f".en_bn.jsonl.tmp.{pid}"

    temp_paths = [verified_tmp, *cat_tmp.values()]
    counts = collections.Counter()
    corpus_counts: dict[str, collections.Counter] = collections.defaultdict(
        collections.Counter
    )
    errors: list[str] = []
    rows_seen = 0
    t0 = time.time()

    f_in = input_path.open("rb", buffering=1024 * 1024)
    f_ver = verified_tmp.open("w", encoding="utf-8", buffering=1024 * 1024)
    f_cat = {
        q: cat_tmp[q].open("w", encoding="utf-8", buffering=1024 * 1024)
        for q in QUALITIES
    }
    try:
        for idx in range(total_chunks):
            vpath = verdict_path(verdicts_root, idx)
            expected = min(chunk_size, total_rows - idx * chunk_size)
            start_index = idx * chunk_size

            verdicts: list[dict] = []
            with vpath.open(encoding="utf-8", buffering=1024 * 1024) as vf:
                for line_no, raw in enumerate(vf):
                    if not raw.strip():
                        fail(errors, f"blank line in {vpath}:{line_no+1}")
                        break
                    try:
                        obj = json.loads(raw)
                    except Exception as e:
                        fail(errors, f"invalid JSON in {vpath}:{line_no+1}: {e}")
                        break
                    if not isinstance(obj, dict):
                        fail(errors, f"non-object verdict in {vpath}:{line_no+1}")
                        break
                    verdicts.append(obj)
                    if len(verdicts) > expected:
                        fail(
                            errors,
                            f"too many verdict rows in {vpath}: > {expected}",
                        )
                        break
            if errors:
                break
            if len(verdicts) != expected:
                fail(
                    errors,
                    f"verdict row count mismatch chunk {idx}: {len(verdicts)} != {expected}",
                )
                break

            for j in range(expected):
                v = verdicts[j]
                line = f_in.readline()
                if not line:
                    fail(errors, f"unexpected EOF in input at row {start_index + j}")
                    break
                try:
                    row = json.loads(line.decode("utf-8"))
                except Exception as e:
                    fail(errors, f"invalid input JSON at row {start_index + j}: {e}")
                    break
                if not isinstance(row, dict):
                    fail(errors, f"non-object input row at {start_index + j}")
                    break

                global_idx = start_index + j
                if v.get("row_index") != global_idx:
                    fail(
                        errors,
                        f"chunk {idx} row {j}: row_index {v.get('row_index')} != {global_idx}",
                    )
                    break
                if v.get("id") != row.get("id"):
                    fail(
                        errors,
                        f"chunk {idx} row {j}: id {v.get('id')!r} != input id {row.get('id')!r}",
                    )
                    break
                q = v.get("quality")
                if q not in VALID_QUALITIES:
                    fail(errors, f"chunk {idx} row {j}: invalid quality {q!r}")
                    break
                reason = v.get("reason")
                issues = v.get("issues")
                if not isinstance(reason, str):
                    fail(errors, f"chunk {idx} row {j}: reason is not a string")
                    break
                if not isinstance(issues, list):
                    fail(errors, f"chunk {idx} row {j}: issues is not a list")
                    break

                out = dict(row)
                out["quality"] = q
                out["quality_reason"] = reason
                out["quality_issues"] = issues
                out["quality_auto_flags"] = []
                line_out = json.dumps(out, ensure_ascii=False) + "\n"
                f_ver.write(line_out)
                f_cat[q].write(line_out)
                counts[q] += 1
                corpus_counts[str(row.get("corpus", "?"))][q] += 1
                rows_seen += 1
            if errors:
                break
            if args.progress_live and (idx + 1) % 1000 == 0:
                print(
                    f"merged chunks {idx+1}/{total_chunks} rows={rows_seen:,} "
                    f"elapsed={time.time()-t0:.1f}s",
                    flush=True,
                )

        if not errors:
            extra = f_in.readline()
            if extra:
                fail(errors, "input file has extra rows beyond chunk_index total_rows")
        if not errors and rows_seen != total_rows:
            fail(errors, f"row count mismatch: {rows_seen} != {total_rows}")
    finally:
        f_in.close()
        f_ver.close()
        for q in QUALITIES:
            f_cat[q].close()

    if errors:
        cleanup_temps(temp_paths)
        print(
            json.dumps(
                {
                    "ok": False,
                    "errors": errors[:50],
                    "rows_seen": rows_seen,
                    "total_rows": total_rows,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        raise SystemExit(1)

    # Atomically move validated outputs into place.
    os.replace(verified_tmp, verified_final)
    for q in QUALITIES:
        os.replace(cat_tmp[q], cat_final[q])

    elapsed = round(time.time() - t0, 2)
    counts_dict = {q: int(counts.get(q, 0)) for q in QUALITIES}
    percent = {
        q: round(counts_dict[q] / max(total_rows, 1) * 100, 2) for q in QUALITIES
    }
    by_corpus = {
        c: {q: int(d.get(q, 0)) for q in QUALITIES}
        for c, d in sorted(corpus_counts.items(), key=lambda kv: -sum(kv[1].values()))
    }

    progress_prev = {}
    if progress_path.exists():
        try:
            progress_prev = json.loads(progress_path.read_text(encoding="utf-8"))
        except Exception:
            progress_prev = {}
    progress = dict(progress_prev)
    progress.update(
        {
            "total": total_rows,
            "completed_rows": total_rows,
            "pending_rows": 0,
            "completed_chunks": total_chunks,
            "total_chunks": total_chunks,
            "chunk_size": chunk_size,
            "counts": counts_dict,
            "percent": percent,
            "failed_chunks_count": 0,
            "failed_chunks": [],
            "errors": [],
            "complete": True,
            "validated_and_finalized": True,
            "finalized_at_epoch": int(time.time()),
            "finalize_seconds": elapsed,
            "by_corpus": by_corpus,
            "outputs": {
                "verified": str(verified_final.relative_to(ROOT))
                if verified_final.is_relative_to(ROOT)
                else str(verified_final),
                "by_quality": {
                    q: str(cat_final[q].relative_to(ROOT))
                    if cat_final[q].is_relative_to(ROOT)
                    else str(cat_final[q])
                    for q in QUALITIES
                },
            },
        }
    )
    progress_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_prog = progress_path.with_suffix(".json.tmp")
    tmp_prog.write_text(
        json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    os.replace(tmp_prog, progress_path)

    print(
        json.dumps(
            {
                "ok": True,
                "total_rows": total_rows,
                "counts": counts_dict,
                "percent": percent,
                "chunks": total_chunks,
                "chunk_size": chunk_size,
                "elapsed_seconds": elapsed,
                "verified_output": str(verified_final),
                "category_outputs": {q: str(cat_final[q]) for q in QUALITIES},
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
