#!/usr/bin/env python3
"""Streaming, memory-safe exact cross-corpus deduplication.

Key normalization (for hashing only; output rows are preserved verbatim):
  * Unicode NFC
  * lowercase
  * collapse all whitespace runs to one ASCII space and strip ends

Hash key (SHA-1, 20 raw bytes):
  normalized_source + "\t" + src_lang + "\t" + normalized_target + "\t" + tgt_lang

The source/target/language tuple makes this an exact *pair* dedup: two rows
with the same source but a different target are still distinct.

Backend selection:
  * total input size < --mem-threshold-mb (default 200 MB): in-memory dict
  * otherwise: temporary SQLite hash table (never holds lines in RAM)

Stages (default --mode all):
  1. en_bn   : opus/*.jsonl + samanantar_bn_clean + bpcc_bn_clean
               -> data/processed/en_bn_dedup.jsonl
  2. release : release_v1_train_clean.jsonl deduped against en_bn + itself
               -> data/processed/release_v1_train_clean_dedup.jsonl
  3. balanced: train_v1_balanced_clean.jsonl deduped against en_bn + release
               + itself -> data/processed/train_v1_balanced_clean_dedup.jsonl

All rows are processed in a single first-seen-wins store for --mode all, so
the three outputs are mutually disjoint exact-pair sets.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import tempfile
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import orjson

    def loads(data: bytes | str) -> Any:
        return orjson.loads(data)
except ImportError:  # pragma: no cover - stdlib fallback

    def loads(data: bytes | str) -> Any:
        if isinstance(data, bytes):
            data = data.decode("utf-8")
        return json.loads(data)


ROOT = Path(__file__).resolve().parents[1]
WS_RE = re.compile(r"\s+")
COMMIT_EVERY = 100_000
PROGRESS_EVERY = 1_000_000
DEFAULT_MEM_THRESHOLD_MB = 200


def repo_path(value: str | Path) -> Path:
    p = Path(value)
    return p if p.is_absolute() else ROOT / p


def rel_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return str(path)


def normalize_for_hash(text: Any) -> str:
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFC", text)
    text = text.lower()
    text = WS_RE.sub(" ", text).strip()
    return text


def row_hash(row: dict[str, Any]) -> tuple[bytes, str, str, str, str]:
    """Return (sha1 digest, norm_src, src_lang, norm_tgt, tgt_lang)."""
    norm_src = normalize_for_hash(row.get("source", ""))
    norm_tgt = normalize_for_hash(row.get("target", ""))
    src_lang = str(row.get("src_lang") or "")
    tgt_lang = str(row.get("tgt_lang") or "")
    key = f"{norm_src}\t{src_lang}\t{norm_tgt}\t{tgt_lang}".encode("utf-8")
    return hashlib.sha1(key).digest(), norm_src, src_lang, norm_tgt, tgt_lang


class InMemoryStore:
    """Small-input backend: dict[20-byte sha1] -> origin id."""

    backend = "memory"
    size_limit_mb = DEFAULT_MEM_THRESHOLD_MB

    def __init__(self) -> None:
        self.seen: dict[bytes, int] = {}

    def add(self, digest: bytes, origin: int) -> tuple[bool, int]:
        existing = self.seen.get(digest)
        if existing is not None:
            return False, existing
        self.seen[digest] = origin
        return True, origin

    def maybe_commit(self) -> None:
        pass

    def close(self) -> None:
        pass

    def __len__(self) -> int:
        return len(self.seen)


class SqliteStore:
    """Large-input backend: temporary on-disk SQLite hash table."""

    backend = "sqlite"

    def __init__(self, path: Path) -> None:
        self.path = path
        self.conn = sqlite3.connect(str(path))
        self.conn.execute("PRAGMA journal_mode=OFF")
        self.conn.execute("PRAGMA synchronous=OFF")
        self.conn.execute("PRAGMA temp_store=MEMORY")
        self.conn.execute("PRAGMA cache_size=-131072")  # ~128 MB page cache
        self.conn.execute("PRAGMA locking_mode=EXCLUSIVE")
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS seen ("
            "h BLOB PRIMARY KEY, origin INTEGER NOT NULL) WITHOUT ROWID"
        )
        self.conn.commit()
        self.cur = self.conn.cursor()
        self.pending = 0
        self._insert = "INSERT OR IGNORE INTO seen (h, origin) VALUES (?, ?)"
        self._select = "SELECT origin FROM seen WHERE h = ?"

    def add(self, digest: bytes, origin: int) -> tuple[bool, int]:
        self.cur.execute(self._insert, (digest, origin))
        self.pending += 1
        if self.cur.rowcount == 1:
            return True, origin
        self.cur.execute(self._select, (digest,))
        row = self.cur.fetchone()
        return False, int(row[0]) if row is not None else origin

    def maybe_commit(self, force: bool = False) -> None:
        if self.pending and (force or self.pending >= COMMIT_EVERY):
            self.conn.commit()
            self.pending = 0

    def close(self) -> None:
        self.maybe_commit(force=True)
        self.conn.close()

    def __len__(self) -> int:
        self.maybe_commit(force=True)
        return int(self.conn.execute("SELECT COUNT(*) FROM seen").fetchone()[0])


class OriginRegistry:
    def __init__(self) -> None:
        self.labels: list[str] = []
        self.ids: dict[str, int] = {}

    def register(self, label: str) -> int:
        if label not in self.ids:
            self.ids[label] = len(self.labels)
            self.labels.append(label)
        return self.ids[label]

    def label(self, origin_id: int) -> str:
        if 0 <= origin_id < len(self.labels):
            return self.labels[origin_id]
        return f"origin-{origin_id}"


def make_input(label: str, group: str, path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"input file not found: {path}")
    if not path.is_file():
        raise ValueError(f"input is not a file: {path}")
    return {
        "label": label,
        "group": group,
        "path": path,
        "bytes": path.stat().st_size,
    }


def build_en_inputs(args: argparse.Namespace) -> list[dict[str, Any]]:
    opus_dir = repo_path(args.opus_dir)
    if not opus_dir.is_dir():
        raise FileNotFoundError(f"opus dir not found: {opus_dir}")
    opus_files = sorted(p for p in opus_dir.glob("*.jsonl") if p.is_file())
    if not opus_files:
        raise FileNotFoundError(f"no *.jsonl files in {opus_dir}")
    inputs = [
        make_input(f"opus/{p.stem}", "opus", p)
        for p in opus_files
    ]
    inputs.append(
        make_input("samanantar_bn_clean", "samanantar", repo_path(args.samanantar))
    )
    inputs.append(make_input("bpcc_bn_clean", "bpcc", repo_path(args.bpcc)))
    return inputs


def open_store(
    inputs: list[dict[str, Any]],
    threshold_mb: int,
    tmp_dir: Path,
    seed_inputs: list[dict[str, Any]] | None = None,
) -> InMemoryStore | SqliteStore:
    total_bytes = sum(x["bytes"] for x in inputs)
    total_bytes += sum(x["bytes"] for x in (seed_inputs or []))
    if total_bytes <= threshold_mb * 1024 * 1024:
        return InMemoryStore()
    return SqliteStore(tmp_dir / "seen.sqlite")


def dedup_file(
    inp: dict[str, Any],
    out_fh: Any,
    store: InMemoryStore | SqliteStore,
    origins: OriginRegistry,
    samples: list[dict[str, Any]],
    samples_per_input: int,
) -> dict[str, Any]:
    label = inp["label"]
    origin_id = origins.register(label)
    rows = 0
    kept = 0
    dups = 0
    parse_errors = 0
    dup_by_origin: Counter[str] = Counter()
    samples_here = 0
    t0 = time.time()

    def flush_batch(buf: list[bytes]) -> None:
        if buf:
            out_fh.writelines(buf)
            buf.clear()

    with inp["path"].open("rb", buffering=8 * 1024 * 1024) as fin:
        out_buf: list[bytes] = []
        for raw in fin:
            if not raw.strip():
                continue
            try:
                row = loads(raw)
            except Exception:
                parse_errors += 1
                continue
            if not isinstance(row, dict):
                parse_errors += 1
                continue

            digest, norm_src, src_lang, norm_tgt, tgt_lang = row_hash(row)
            is_new, existing_origin = store.add(digest, origin_id)
            rows += 1
            if is_new:
                kept += 1
                out_buf.append(raw if raw.endswith(b"\n") else raw + b"\n")
                if len(out_buf) >= 4096:
                    flush_batch(out_buf)
            else:
                dups += 1
                existing_label = origins.label(existing_origin)
                dup_by_origin[existing_label] += 1
                if samples_here < samples_per_input and len(samples) < 30:
                    samples.append(
                        {
                            "stage": inp["stage"],
                            "dropped_from": label,
                            "first_seen_in": existing_label,
                            "hash": digest.hex(),
                            "norm_src": norm_src,
                            "src_lang": src_lang,
                            "norm_tgt": norm_tgt,
                            "tgt_lang": tgt_lang,
                            "matched": False,
                        }
                    )
                    samples_here += 1
            if rows % PROGRESS_EVERY == 0:
                store.maybe_commit()
                print(
                    f"    {label}: {rows:,} rows | kept {kept:,} | dup {dups:,}",
                    flush=True,
                )
            elif rows % 10_000 == 0:
                store.maybe_commit()
        flush_batch(out_buf)
    store.maybe_commit()

    elapsed = time.time() - t0
    rec = {
        "label": label,
        "group": inp["group"],
        "path": rel_path(inp["path"]),
        "input_bytes": inp["bytes"],
        "rows": rows,
        "kept": kept,
        "duplicates_dropped": dups,
        "dup_rate": round(dups / rows, 6) if rows else 0.0,
        "parse_errors": parse_errors,
        "duplicates_by_origin": dict(dup_by_origin.most_common()),
        "seconds": round(elapsed, 2),
    }
    print(
        f"  {label}: rows={rows:,} kept={kept:,} dup={dups:,} "
        f"({rec['dup_rate'] * 100:.2f}% dup) in {elapsed:.1f}s",
        flush=True,
    )
    return rec, dup_by_origin


def aggregate_by_source(by_file: list[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[str, dict[str, Any]] = {}
    for rec in by_file:
        g = rec["group"]
        slot = groups.setdefault(
            g,
            {
                "input_files": 0,
                "rows": 0,
                "kept": 0,
                "duplicates_dropped": 0,
                "duplicates_by_origin": Counter(),
                "parse_errors": 0,
                "files": [],
            },
        )
        slot["input_files"] += 1
        slot["rows"] += rec["rows"]
        slot["kept"] += rec["kept"]
        slot["duplicates_dropped"] += rec["duplicates_dropped"]
        slot["parse_errors"] += rec["parse_errors"]
        slot["duplicates_by_origin"].update(rec["duplicates_by_origin"])
        slot["files"].append(rec["label"])
    out: dict[str, Any] = {}
    for name, slot in groups.items():
        rows = slot["rows"]
        dups = slot["duplicates_dropped"]
        out[name] = {
            "input_files": slot["input_files"],
            "files": slot["files"],
            "rows": rows,
            "kept": slot["kept"],
            "duplicates_dropped": dups,
            "dup_rate": round(dups / rows, 6) if rows else 0.0,
            "parse_errors": slot["parse_errors"],
            "duplicates_by_origin": dict(slot["duplicates_by_origin"].most_common()),
        }
    return out


def run_stage(
    stage: str,
    inputs: list[dict[str, Any]],
    out_path: Path,
    store: InMemoryStore | SqliteStore,
    origins: OriginRegistry,
    samples: list[dict[str, Any]],
    *,
    samples_per_input: int = 3,
    output_for_verify: bool = True,
) -> dict[str, Any]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"\n[{stage}] -> {rel_path(out_path)}", flush=True)
    staged_inputs = []
    for item in inputs:
        x = dict(item)
        x["stage"] = stage
        staged_inputs.append(x)
    by_file: list[dict[str, Any]] = []
    combined_dup_origins: Counter[str] = Counter()
    t0 = time.time()
    with out_path.open("wb", buffering=8 * 1024 * 1024) as fout:
        for inp in staged_inputs:
            rec, dup_origins = dedup_file(
                inp, fout, store, origins, samples, samples_per_input
            )
            by_file.append(rec)
            combined_dup_origins.update(dup_origins)
    elapsed = time.time() - t0
    rows = sum(r["rows"] for r in by_file)
    kept = sum(r["kept"] for r in by_file)
    dups = sum(r["duplicates_dropped"] for r in by_file)
    parse_errors = sum(r["parse_errors"] for r in by_file)
    result = {
        "stage": stage,
        "output": rel_path(out_path),
        "output_bytes": out_path.stat().st_size,
        "backend": store.backend,
        "input_rows": rows,
        "unique_rows": kept,
        "duplicates_dropped": dups,
        "dup_rate": round(dups / rows, 6) if rows else 0.0,
        "keep_rate": round(kept / rows, 6) if rows else 0.0,
        "parse_errors": parse_errors,
        "by_source": aggregate_by_source(by_file),
        "by_file": by_file,
        "duplicates_by_origin": dict(combined_dup_origins.most_common()),
        "seconds": round(elapsed, 2),
    }
    print(
        f"[{stage}] total rows={rows:,} unique={kept:,} dup={dups:,} "
        f"({result['dup_rate'] * 100:.2f}%) in {elapsed:.1f}s",
        flush=True,
    )
    return result


def verify_samples(
    output_paths: list[tuple[str, Path, int]],
    samples: list[dict[str, Any]],
    extra_scan_paths: list[Path] | None = None,
) -> dict[str, Any]:
    """Re-scan output rows: verify row counts + sampled dropped rows are
    normalized-identical to a kept output row."""
    actual_counts: dict[str, int] = {}
    sample_by_hash: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in samples:
        sample_by_hash[s["hash"]].append(s)

    scan: list[tuple[str | None, Path, int | None]] = [
        (stage, path, count) for stage, path, count in output_paths
    ]
    for path in extra_scan_paths or []:
        scan.append((None, path, None))

    for stage, path, expected_count in scan:
        if not path.exists():
            if stage is not None:
                actual_counts[stage] = -1
            continue
        n = 0
        with path.open("rb", buffering=8 * 1024 * 1024) as fin:
            for raw in fin:
                if not raw.strip():
                    continue
                n += 1
                if not sample_by_hash:
                    continue
                try:
                    row = loads(raw)
                except Exception:
                    continue
                if not isinstance(row, dict):
                    continue
                digest, norm_src, src_lang, norm_tgt, tgt_lang = row_hash(row)
                hx = digest.hex()
                if hx not in sample_by_hash:
                    continue
                for s in sample_by_hash[hx]:
                    if s.get("matched"):
                        continue
                    if (
                        s["norm_src"] == norm_src
                        and s["norm_tgt"] == norm_tgt
                        and s["src_lang"] == src_lang
                        and s["tgt_lang"] == tgt_lang
                    ):
                        s["matched"] = True
                        s["matched_in"] = rel_path(path)
                    else:
                        s["mismatch"] = rel_path(path)
        if stage is not None:
            actual_counts[stage] = n
            print(
                f"[verify] {stage}: {n:,} rows in {rel_path(path)} "
                f"(expected {expected_count:,})",
                flush=True,
            )
        elif sample_by_hash:
            print(
                f"[verify] scanned {n:,} rows in {rel_path(path)} for sample matching",
                flush=True,
            )

    count_ok = {
        stage: actual_counts.get(stage) == count
        for stage, _path, count in output_paths
    }
    matched = sum(1 for s in samples if s.get("matched"))
    mismatched = [
        s for s in samples if s.get("mismatch") or not s.get("matched")
    ]
    result = {
        "output_row_counts": actual_counts,
        "expected_row_counts": {stage: count for stage, _p, count in output_paths},
        "row_counts_match": count_ok,
        "samples_checked": len(samples),
        "samples_matched": matched,
        "samples_failed": len(samples) - matched,
        "all_samples_ok": matched == len(samples),
        "samples": samples,
    }
    print(
        f"[verify] row counts ok={all(count_ok.values())}; "
        f"normalized sample match {matched}/{len(samples)}",
        flush=True,
    )
    if mismatched:
        for s in mismatched[:5]:
            print(f"  SAMPLE FAILED: {s}", file=sys.stderr)
    return result


def seed_store_from_dedup(
    seed_path: Path,
    store: InMemoryStore | SqliteStore,
    origins: OriginRegistry,
    label: str = "en_bn_dedup_seed",
) -> int:
    if not seed_path.exists():
        raise FileNotFoundError(f"seed dedup file not found: {seed_path}")
    origin_id = origins.register(label)
    n = 0
    with seed_path.open("rb", buffering=8 * 1024 * 1024) as fin:
        for raw in fin:
            if not raw.strip():
                continue
            row = loads(raw)
            digest, *_ = row_hash(row)
            store.add(digest, origin_id)
            n += 1
            if n % PROGRESS_EVERY == 0:
                store.maybe_commit()
                print(f"  seeded {n:,} rows from {rel_path(seed_path)}", flush=True)
            elif n % 10_000 == 0:
                store.maybe_commit()
    store.maybe_commit()
    print(f"[seed] loaded {n:,} unique rows from {rel_path(seed_path)}", flush=True)
    return n


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--mode",
        choices=["all", "en", "mixes"],
        default="all",
        help="all: en then release+balanced; en: en only; mixes: seed from en dedup then release+balanced",
    )
    ap.add_argument("--opus-dir", default="data/interim/opus")
    ap.add_argument("--samanantar", default="data/interim/samanantar_bn_clean.jsonl")
    ap.add_argument("--bpcc", default="data/interim/bpcc_bn_clean.jsonl")
    ap.add_argument("--release", default="data/processed/release_v1_train_clean.jsonl")
    ap.add_argument("--balanced", default="data/processed/train_v1_balanced_clean.jsonl")
    ap.add_argument("--en-dedup", default="data/processed/en_bn_dedup.jsonl")
    ap.add_argument("--out-dir", default="data/processed")
    ap.add_argument(
        "--en-out", default="", help="override en output (default: <out-dir>/en_bn_dedup.jsonl)"
    )
    ap.add_argument(
        "--release-out",
        default="",
        help="override release output (default: <out-dir>/release_v1_train_clean_dedup.jsonl)",
    )
    ap.add_argument(
        "--balanced-out",
        default="",
        help="override balanced output (default: <out-dir>/train_v1_balanced_clean_dedup.jsonl)",
    )
    ap.add_argument("--summary", default="", help="default: <out-dir>/dedup_summary.json")
    ap.add_argument(
        "--mem-threshold-mb",
        type=int,
        default=DEFAULT_MEM_THRESHOLD_MB,
        help="use in-memory hash set below this total input size; sqlite above",
    )
    ap.add_argument(
        "--samples-per-input",
        type=int,
        default=3,
        help="number of dropped-row samples kept per input file for verification",
    )
    ap.add_argument(
        "--no-verify",
        action="store_true",
        help="skip the post-run verification pass over output files",
    )
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    out_dir = repo_path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    en_out = repo_path(args.en_out) if args.en_out else out_dir / "en_bn_dedup.jsonl"
    release_out = (
        repo_path(args.release_out)
        if args.release_out
        else out_dir / "release_v1_train_clean_dedup.jsonl"
    )
    balanced_out = (
        repo_path(args.balanced_out)
        if args.balanced_out
        else out_dir / "train_v1_balanced_clean_dedup.jsonl"
    )
    summary_path = (
        repo_path(args.summary) if args.summary else out_dir / "dedup_summary.json"
    )

    stage_inputs: dict[str, list[dict[str, Any]]] = {}
    seed_inputs: list[dict[str, Any]] = []
    if args.mode in ("all", "en"):
        stage_inputs["en_bn"] = build_en_inputs(args)
    if args.mode in ("all", "mixes"):
        if args.mode == "mixes":
            en_dedup_path = repo_path(args.en_dedup)
            seed_inputs.append(
                {
                    "label": "en_bn_dedup_seed",
                    "group": "en_bn",
                    "path": en_dedup_path,
                    "bytes": en_dedup_path.stat().st_size if en_dedup_path.exists() else 0,
                }
            )
        stage_inputs["release"] = [
            make_input(
                "release_v1_train_clean", "release", repo_path(args.release)
            )
        ]
        stage_inputs["balanced"] = [
            make_input(
                "train_v1_balanced_clean", "balanced", repo_path(args.balanced)
            )
        ]

    all_current_inputs = [x for items in stage_inputs.values() for x in items]
    total_bytes = sum(x["bytes"] for x in all_current_inputs) + sum(
        x["bytes"] for x in seed_inputs
    )
    backend_choice = (
        "memory"
        if total_bytes <= args.mem_threshold_mb * 1024 * 1024
        else "sqlite"
    )
    print(
        f"dedup mode={args.mode} backend={backend_choice} "
        f"total_input={total_bytes / (1024 ** 3):.2f} GiB "
        f"(threshold={args.mem_threshold_mb} MB)",
        flush=True,
    )

    origins = OriginRegistry()
    samples: list[dict[str, Any]] = []
    stages: dict[str, Any] = {}
    verify_targets: list[tuple[str, Path, int]] = []

    with tempfile.TemporaryDirectory(prefix="anukom_dedup_") as tmp:
        tmp_dir = Path(tmp)
        store = open_store(
            all_current_inputs, args.mem_threshold_mb, tmp_dir, seed_inputs=seed_inputs
        )
        try:
            if args.mode == "mixes":
                seeded = seed_store_from_dedup(
                    repo_path(args.en_dedup), store, origins
                )
            else:
                seeded = 0

            if args.mode in ("all", "en"):
                stages["en_bn"] = run_stage(
                    "en_bn",
                    stage_inputs["en_bn"],
                    en_out,
                    store,
                    origins,
                    samples,
                    samples_per_input=args.samples_per_input,
                )
                verify_targets.append(
                    ("en_bn", en_out, stages["en_bn"]["unique_rows"])
                )

            if args.mode in ("all", "mixes"):
                stages["release"] = run_stage(
                    "release",
                    stage_inputs["release"],
                    release_out,
                    store,
                    origins,
                    samples,
                    samples_per_input=args.samples_per_input,
                )
                verify_targets.append(
                    ("release", release_out, stages["release"]["unique_rows"])
                )
                stages["balanced"] = run_stage(
                    "balanced",
                    stage_inputs["balanced"],
                    balanced_out,
                    store,
                    origins,
                    samples,
                    samples_per_input=args.samples_per_input,
                )
                verify_targets.append(
                    ("balanced", balanced_out, stages["balanced"]["unique_rows"])
                )
            total_unique = len(store)
        finally:
            store.close()

    verification: dict[str, Any]
    if args.no_verify:
        verification = {"skipped": True}
    else:
        # Samples from release/balanced may match rows in en_bn_dedup; include
        # the seed file only for sample matching, not as a count target.
        extra_scan: list[Path] = []
        if args.mode == "mixes":
            seed_path = repo_path(args.en_dedup)
            if seed_path.exists():
                extra_scan.append(seed_path)
        verification = verify_samples(
            verify_targets, samples, extra_scan_paths=extra_scan
        )

    summary: dict[str, Any] = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "mode": args.mode,
        "backend": backend_choice,
        "threshold_mb": args.mem_threshold_mb,
        "normalization": "NFC + lowercase + collapse whitespace (hash only)",
        "hash_key": "sha1(norm_source + '\\t' + src_lang + '\\t' + norm_target + '\\t' + tgt_lang)",
        "precedence": "first-seen wins; inputs processed in listed order",
        "stages": stages,
    }
    if args.mode == "all":
        summary["en_bn_unique_rows"] = stages["en_bn"]["unique_rows"]
        summary["release_additional_unique_rows"] = stages["release"]["unique_rows"]
        summary["balanced_additional_unique_rows"] = stages["balanced"]["unique_rows"]
        summary["combined_unique_rows"] = (
            stages["en_bn"]["unique_rows"]
            + stages["release"]["unique_rows"]
            + stages["balanced"]["unique_rows"]
        )
        summary["combined_input_rows"] = sum(
            s["input_rows"] for s in stages.values()
        )
        summary["combined_duplicates_dropped"] = sum(
            s["duplicates_dropped"] for s in stages.values()
        )
        summary["combined_dup_rate"] = (
            round(
                summary["combined_duplicates_dropped"]
                / summary["combined_input_rows"],
                6,
            )
            if summary["combined_input_rows"]
            else 0.0
        )
    elif args.mode == "en":
        summary["en_bn_unique_rows"] = stages["en_bn"]["unique_rows"]
    else:
        summary["seeded_en_bn_unique_rows"] = seeded
        summary["release_additional_unique_rows"] = stages["release"]["unique_rows"]
        summary["balanced_additional_unique_rows"] = stages["balanced"]["unique_rows"]
        summary["combined_additional_unique_rows"] = (
            stages["release"]["unique_rows"] + stages["balanced"]["unique_rows"]
        )
    summary["verification"] = verification
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"\nwrote {rel_path(summary_path)}", flush=True)

    ok = True
    if not args.no_verify:
        ok = (
            verification.get("all_samples_ok", False)
            and all(verification.get("row_counts_match", {}).values())
        )
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
