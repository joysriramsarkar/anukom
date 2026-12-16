#!/usr/bin/env python3
"""Measure the data/ tree on disk and regenerate reports/dataset_inventory.md.

What it does:
  * walks data/ (and kaggle/data/ when present)
  * measures `du -sh` with the system `du` command for every data/* subdirectory
  * counts files recursively, actual JSONL rows (newline count), and other text lines
  * measures key files (size, rows, mtime, git-tracked, JSON record counts)
  * if data/processed/dedup_summary.json exists, includes the cross-corpus dedup
    numbers from that summary
  * prints the measured values and writes reports/dataset_inventory.md

Run:
  .venv/bin/python scripts/verify_data_inventory.py
"""

from __future__ import annotations

import argparse
import collections
import json
import subprocess
from datetime import date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
JSONL_EXT = {".jsonl"}
TEXT_EXT = {".jsonl", ".json", ".txt", ".tsv", ".csv", ".md", ".yaml", ".yml"}
SKIP_PARTS = {".cache"}


def fmt_size(n: int) -> str:
    if n < 1024:
        return f"{n}B"
    for unit in ("K", "M", "G", "T"):
        n_f = n / 1024
        if n_f < 1024 or unit == "T":
            return f"{n_f:.1f}{unit}"
        n = n_f
    return f"{n}B"


def fast_lines(p: Path) -> int:
    """Count newline bytes quickly; add 1 if the file has a non-newline tail."""
    n = 0
    last = b""
    with p.open("rb") as f:
        while True:
            chunk = f.read(8 * 1024 * 1024)
            if not chunk:
                break
            n += chunk.count(b"\n")
            last = chunk[-1:]
    if last and last != b"\n":
        n += 1
    return n


def du_sh(p: Path) -> str:
    try:
        out = subprocess.run(
            ["du", "-sh", "--", str(p)],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        return out.split("\t", 1)[0]
    except Exception:
        total = 0
        for f in p.rglob("*"):
            if f.is_file():
                try:
                    total += f.stat().st_size
                except OSError:
                    pass
        return fmt_size(total)


def git_tracked_files() -> set[str]:
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z"],
            capture_output=True,
            check=True,
        ).stdout
        return {x.decode("utf-8", "replace") for x in out.split(b"\x00") if x}
    except Exception:
        return set()


def json_record_count(path: Path) -> int | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict):
        if isinstance(data.get("total"), int):
            return int(data["total"])
        cats = data.get("categories")
        if isinstance(cats, dict):
            total = 0
            for v in cats.values():
                if isinstance(v, list):
                    total += len(v)
            if total:
                return total
    return None


def collect_files(
    base: Path,
    tracked: set[str],
    line_cache: dict[str, int],
) -> list[dict[str, Any]]:
    files: list[dict[str, Any]] = []
    if not base.exists():
        return files
    for p in sorted(base.rglob("*")):
        if not p.is_file():
            continue
        if SKIP_PARTS & set(p.parts):
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        rel = str(p.relative_to(ROOT))
        suffix = p.suffix.lower()
        lines = None
        if suffix in TEXT_EXT:
            if rel not in line_cache:
                line_cache[rel] = fast_lines(p)
            lines = line_cache[rel]
        files.append(
            {
                "path": rel,
                "size": st.st_size,
                "lines": lines,
                "is_jsonl": suffix in JSONL_EXT,
                "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d"),
                "tracked": rel in tracked,
            }
        )
    return files


def stats_for(files: list[dict[str, Any]], prefix: str) -> dict[str, Any]:
    sel = [f for f in files if f["path"].startswith(prefix)]
    jsonl = [f for f in sel if f["is_jsonl"]]
    return {
        "size": sum(f["size"] for f in sel),
        "files": len(sel),
        "jsonl_files": len(jsonl),
        "jsonl_rows": sum(f["lines"] or 0 for f in jsonl),
        "text_lines": sum(f["lines"] or 0 for f in sel),
    }


def flores_legacy_comparison() -> dict[str, Any]:
    """Compare legacy data/eval/flores_* copies with flores200_* by pairs."""
    eval_dir = ROOT / "data" / "eval"
    legacy_files = sorted(eval_dir.glob("flores_*.jsonl"))
    legacy_rows = 0
    overlap = 0
    different_files: list[str] = []

    def pairs_of(path: Path) -> set[tuple[str, str]]:
        out: set[tuple[str, str]] = set()
        with path.open(encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                out.add((r.get("source", ""), r.get("target", "")))
        return out

    for lf in legacy_files:
        new_name = "flores200_" + lf.name[len("flores_") :]
        nf = eval_dir / new_name
        lp = pairs_of(lf)
        legacy_rows += len(lp)
        if nf.exists():
            np = pairs_of(nf)
            ov = len(lp & np)
            overlap += ov
            if ov != len(lp) or len(lp) != len(np):
                different_files.append(lf.name)
    return {
        "legacy_files": len(legacy_files),
        "legacy_rows": legacy_rows,
        "overlap_rows": overlap,
        "different_files": different_files,
    }


def build_report(
    files: list[dict[str, Any]],
    du_map: dict[str, str],
    dedup_summary: dict[str, Any] | None,
    tracked: set[str],
) -> str:
    today = date.today().isoformat()
    by_path = {f["path"]: f for f in files}
    data_root = ROOT / "data"
    top_dirs = sorted(p for p in data_root.iterdir() if p.is_dir())
    out: list[str] = []
    add = out.append

    add("# Dataset Inventory — measured on disk")
    add("")
    add(
        f"Generated on **{today}** by `scripts/verify_data_inventory.py`. "
        "Every number below (sizes, file counts, rows, dedup counts) is measured "
        "by that script from the files on disk (dedup counts are read from "
        "`data/processed/dedup_summary.json`, produced by `scripts/dedup_corpora.py`)."
    )
    add("")
    add(
        "Row counts are actual newline counts of `.jsonl` files (fast binary scan). "
        "`du -sh` values are from the system `du -sh` command. "
        "`data/eval/legacy/` was **not** created: the `data/eval/flores_*` copies "
        "are still referenced by `scripts/make_kaggle_data.py` and "
        "`scripts/run_baselines.sh` (and the logical set names in "
        "`configs/data.yaml`), so they were left in place; the newer "
        "`flores200_*` files are the canonical FLORES-200 slices."
    )
    add("")

    add("## 1. Directory summary (`data/*` subdirectories)")
    add("")
    add(
        "| Location | `du -sh` | Files (recursive) | `.jsonl` files | "
        "`.jsonl` rows | All counted text lines | Git status |"
    )
    add("|---|---:|---:|---:|---:|---:|---|")
    status_note = {
        "data/raw": "ignored (`data/raw/`)",
        "data/interim": "ignored (`data/interim/`)",
        "data/processed": "ignored (`data/processed/`)",
        "data/eval": "ignored (`data/eval/`)",
        "data/good quality": "tracked/untracked mix — local curated corpus",
        "data/gold": "ignored; empty",
        "data/synthetic": "ignored; empty",
        "data/cards": "tracked",
        "data/manifests": "tracked (`!data/manifests/*.md|yaml`)",
    }
    for p in top_dirs:
        rel = str(p.relative_to(ROOT))
        s = stats_for(files, rel + "/")
        if s["files"] == 0 and rel not in du_map:
            pass
        add(
            f"| `{rel}` | {du_map.get(rel, '—')} | {s['files']} | "
            f"{s['jsonl_files']} | {s['jsonl_rows']:,} | {s['text_lines']:,} | "
            f"{status_note.get(rel, '—')} |"
        )
    data_stats = stats_for(files, "data/")
    add(
        f"| **`data/` total** | **{du_map.get('data', fmt_size(data_stats['size']))}** | "
        f"**{data_stats['files']}** | **{data_stats['jsonl_files']}** | "
        f"**{data_stats['jsonl_rows']:,}** | **{data_stats['text_lines']:,}** | |"
    )
    kaggle_stats = stats_for(files, "kaggle/data/")
    if kaggle_stats["files"]:
        add(
            f"| `kaggle/data` | {du_map.get('kaggle/data', fmt_size(kaggle_stats['size']))} | "
            f"{kaggle_stats['files']} | {kaggle_stats['jsonl_files']} | "
            f"{kaggle_stats['jsonl_rows']:,} | {kaggle_stats['text_lines']:,} | "
            "local Kaggle snapshot |"
        )
    add("")

    add("## 2. Key files (measured)")
    add("")
    add("| File | Size | Rows / lines | Date | Tracked? |")
    add("|---|---:|---:|---|---|")
    key_files = [
        "data/processed/en_bn_dedup.jsonl",
        "data/processed/release_v1_train_clean_dedup.jsonl",
        "data/processed/train_v1_balanced_clean_dedup.jsonl",
        "data/processed/research_v1_train.jsonl",
        "data/processed/research_v1_train_clean.jsonl",
        "data/processed/research_v1_dev.jsonl",
        "data/processed/release_v1_train.jsonl",
        "data/processed/release_v1_train_clean.jsonl",
        "data/processed/release_v1_dev.jsonl",
        "data/processed/train_v1_balanced.jsonl",
        "data/processed/train_v1_balanced_clean.jsonl",
        "data/processed/dev_v1_small.jsonl",
        "data/processed/train_100k_cjk_filtered.jsonl",
        "data/processed/train_100k_clean.jsonl",
        "data/processed/train_100k_clean_v2.jsonl",
        "data/interim/samanantar_bn.jsonl",
        "data/interim/samanantar_bn_clean.jsonl",
        "data/interim/bpcc_bn.jsonl",
        "data/interim/bpcc_bn_clean.jsonl",
        "data/interim/mono/bnwiki.jsonl",
        "kaggle/data/train_100k.jsonl",
        "data/interim/_tiny100_train.jsonl",
        "data/interim/_tiny20_heldout.jsonl",
        "data/interim/_smoke.jsonl",
    ]
    seen_keys: set[str] = set()
    for k in key_files:
        if k in seen_keys:
            continue
        seen_keys.add(k)
        f = by_path.get(k)
        if not f:
            add(f"| `{k}` | — | **missing** | | |")
            continue
        add(
            f"| `{k}` | {fmt_size(f['size'])} | {(f['lines'] or 0):,} | "
            f"{f['mtime']} | {f['tracked']} |"
        )
    gq_dir = ROOT / "data" / "good quality"
    if gq_dir.is_dir():
        for p in sorted(gq_dir.glob("*.json")):
            rel = str(p.relative_to(ROOT))
            if rel in seen_keys:
                continue
            f = by_path.get(rel)
            if not f:
                continue
            recs = json_record_count(p)
            extra = f" (records={recs:,})" if recs is not None else ""
            add(
                f"| `{rel}` | {fmt_size(f['size'])} | {(f['lines'] or 0):,}{extra} | "
                f"{f['mtime']} | {f['tracked']} |"
            )
    add("")

    add("## 3. Interim OPUS en→bn shards (`data/interim/opus/*.jsonl`)")
    add("")
    add("| File | Size | Rows |")
    add("|---|---:|---:|")
    opus_files = sorted(
        (
            f
            for f in files
            if f["path"].startswith("data/interim/opus/") and f["is_jsonl"]
        ),
        key=lambda x: x["path"],
    )
    for f in opus_files:
        add(f"| `{f['path']}` | {fmt_size(f['size'])} | {(f['lines'] or 0):,} |")
    add(
        f"| **opus total** | **{fmt_size(sum(f['size'] for f in opus_files))}** | "
        f"**{sum((f['lines'] or 0) for f in opus_files):,}** |"
    )
    add("")

    add("## 4. Interim clean CJK shards (`data/interim/opus_cjk/*.jsonl`)")
    add("")
    add("| File | Size | Rows |")
    add("|---|---:|---:|")
    for f in sorted(
        (
            f
            for f in files
            if f["path"].startswith("data/interim/opus_cjk/") and f["is_jsonl"]
        ),
        key=lambda x: x["path"],
    ):
        add(f"| `{f['path']}` | {fmt_size(f['size'])} | {(f['lines'] or 0):,} |")
    add("")

    add("## 5. Raw data (`data/raw`) by second-level group")
    add("")
    add("| Group | `du -sh` | Files |")
    add("|---|---:|---:|")
    groups: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for f in files:
        if f["path"].startswith("data/raw/"):
            parts = Path(f["path"]).parts
            key = "/".join(parts[:3]) if len(parts) > 3 else "/".join(parts[:2])
            groups[key].append(f)
    for key in sorted(groups):
        sel = groups[key]
        rel_dir = ROOT / key
        size_s = du_sh(rel_dir) if rel_dir.is_dir() else fmt_size(sum(x["size"] for x in sel))
        add(f"| `{key}` | {size_s} | {len(sel)} |")
    add("")

    add("## 6. Eval data (`data/eval`)")
    add("")
    add("| Location | Size | Files | Rows / lines |")
    add("|---|---:|---:|---:|")
    eval_root = ROOT / "data" / "eval"
    if eval_root.is_dir():
        for d in sorted(p for p in eval_root.iterdir() if p.is_dir()):
            rel = str(d.relative_to(ROOT))
            s = stats_for(files, rel + "/")
            add(f"| `{rel}/` | {du_sh(d)} | {s['files']} | {s['jsonl_rows']:,} JSONL rows |")
    for f in sorted(
        (f for f in files if f["path"].startswith("data/eval/") and "/" not in f["path"][len("data/eval/"):] and f["is_jsonl"]),
        key=lambda x: x["path"],
    ):
        add(
            f"| `{f['path']}` | {fmt_size(f['size'])} | 1 | "
            f"{(f['lines'] or 0):,} |"
        )
    add("")
    fl_cmp = flores_legacy_comparison()
    add(
        f"Legacy note: `data/eval/flores_*.jsonl` ({fl_cmp['legacy_files']} files, "
        f"{fl_cmp['legacy_rows']:,} pair rows) are older FLORES copies; the newer "
        "`data/eval/flores200_*.jsonl` are the canonical FLORES-200 slices. "
        f"{fl_cmp['overlap_rows']:,}/{fl_cmp['legacy_rows']:,} legacy pair rows "
        "exactly match a pair in the corresponding `flores200_*` file"
        + (
            f" (differences: {', '.join(fl_cmp['different_files'])})"
            if fl_cmp["different_files"]
            else ""
        )
        + ". The legacy files are referenced on disk by "
        "`scripts/make_kaggle_data.py` and `scripts/run_baselines.sh` (and by the "
        "logical eval-set names in `configs/data.yaml`), so they were left in "
        "place and not moved to `data/eval/legacy/`."
    )
    add("")

    add("## 7. Cross-corpus exact dedup (`data/processed/*_dedup.jsonl`)")
    add("")
    if dedup_summary and dedup_summary.get("stages"):
        add(
            "Produced by `scripts/dedup_corpora.py` (SHA-1 of normalized "
            "source+langs+normalized target+langs; NFC, lowercase, collapse "
            "whitespace for hashing only; first-seen wins; outputs preserve rows)."
        )
        add("")
        add(
            "| Stage / input set | Input rows | Unique rows kept | Dup rows dropped | "
            "Dup rate | Output |"
        )
        add("|---|---:|---:|---:|---:|---|")
        for stage_name, s in dedup_summary["stages"].items():
            add(
                f"| `{stage_name}` | {s['input_rows']:,} | {s['unique_rows']:,} | "
                f"{s['duplicates_dropped']:,} | {s['dup_rate'] * 100:.2f}% | "
                f"`{s['output']}` |"
            )
        add("")
        en_s = dedup_summary["stages"].get("en_bn")
        if en_s:
            add("Duplicate breakdown for the en→bn union by source (first-seen order opus → samanantar → bpcc):")
            add("")
            add("| Source group | Files | Input rows | Unique kept | Duplicates dropped | Dup rate |")
            add("|---|---:|---:|---:|---:|---:|")
            for group, g in en_s.get("by_source", {}).items():
                add(
                    f"| `{group}` | {g['input_files']} | {g['rows']:,} | "
                    f"{g['kept']:,} | {g['duplicates_dropped']:,} | "
                    f"{g['dup_rate'] * 100:.2f}% |"
                )
            add("")
        if "combined_unique_rows" in dedup_summary:
            add(
                "**Corrected unique-data statement:** the headline en→bn union is "
                f"{dedup_summary['stages']['en_bn']['input_rows']:,} "
                f"input rows, of which **{dedup_summary.get('en_bn_unique_rows', 0):,}** "
                "are unique exact pairs after normalization. Adding the disjoint "
                "`release_v1_train_clean` and `train_v1_balanced_clean` outputs "
                f"({dedup_summary.get('release_additional_unique_rows', 0):,} + "
                f"{dedup_summary.get('balanced_additional_unique_rows', 0):,} new rows) "
                f"gives **{dedup_summary['combined_unique_rows']:,}** unique rows across "
                f"all three outputs (from {dedup_summary['combined_input_rows']:,} "
                "input rows, "
                f"{dedup_summary['combined_duplicates_dropped']:,} duplicates dropped, "
                f"{dedup_summary['combined_dup_rate'] * 100:.2f}% dup rate). "
                "The old 7.9M en→bn headline was not a unique count."
            )
            add("")
    else:
        add(
            "`data/processed/dedup_summary.json` is missing; run "
            "`.venv/bin/python scripts/dedup_corpora.py --mode all` first."
        )
        add("")

    add("## 8. Lineage")
    add("")
    add("```")
    add("data/raw/ (OPUS en-bn + CJK, Samanantar, Wikipedia, BPCC sample, eval zips)")
    en_s = (dedup_summary or {}).get("stages", {}).get("en_bn", {})
    rel_s = (dedup_summary or {}).get("stages", {}).get("release", {})
    bal_s = (dedup_summary or {}).get("stages", {}).get("balanced", {})
    if en_s:
        add(
            f"  -> data/interim/ clean shards: opus + samanantar + bpcc = "
            f"{en_s['input_rows']:,} rows -> data/processed/en_bn_dedup.jsonl "
            f"({en_s['unique_rows']:,} unique)"
        )
        add(
            f"  -> release_v1_train_clean.jsonl ({rel_s.get('input_rows', 0):,} rows) "
            f"-> release_v1_train_clean_dedup.jsonl ({rel_s.get('unique_rows', 0):,} new unique)"
        )
        add(
            f"  -> train_v1_balanced_clean.jsonl ({bal_s.get('input_rows', 0):,} rows) "
            f"-> train_v1_balanced_clean_dedup.jsonl ({bal_s.get('unique_rows', 0):,} new unique)"
        )
    add("data/processed/ legacy mixes: research_v1_train*, release_v1_*, train_v1_balanced*")
    add("data/eval/ FLORES+/FLORES-200/IN22 eval slices — evaluation only, not training")
    add("data/good quality/ curated bn-ja corpus — local verified data")
    add("```")
    add("")
    add("## 9. Verify yourself")
    add("")
    add("```bash")
    add(".venv/bin/python scripts/verify_data_inventory.py")
    add("du -sh data/*")
    add("wc -l data/processed/*_dedup.jsonl")
    add("git status --short")
    add("```")
    add("")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--report", default="reports/dataset_inventory.md")
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args(argv)

    tracked = git_tracked_files()
    line_cache: dict[str, int] = {}
    files = collect_files(ROOT / "data", tracked, line_cache)
    files += collect_files(ROOT / "kaggle" / "data", tracked, line_cache)

    # Print per-subdirectory measurements.
    print(f"files inventoried: {len(files)}")
    print(f"{'location':<24} {'du -sh':>8} {'files':>7} {'jsonl':>7} {'jsonl_rows':>14}")
    data_root = ROOT / "data"
    du_map: dict[str, str] = {}
    du_map["data"] = du_sh(data_root)
    print(
        f"{'data/ (total)':<24} {du_map['data']:>8} "
        f"{stats_for(files, 'data/')['files']:>7} "
        f"{stats_for(files, 'data/')['jsonl_files']:>7} "
        f"{stats_for(files, 'data/')['jsonl_rows']:>14,}"
    )
    for p in sorted(x for x in data_root.iterdir() if x.is_dir()):
        rel = str(p.relative_to(ROOT))
        du_map[rel] = du_sh(p)
        s = stats_for(files, rel + "/")
        print(
            f"{rel:<24} {du_map[rel]:>8} {s['files']:>7} "
            f"{s['jsonl_files']:>7} {s['jsonl_rows']:>14,}"
        )
    kd = ROOT / "kaggle" / "data"
    if kd.is_dir():
        ks = stats_for(files, "kaggle/data/")
        du_map["kaggle/data"] = du_sh(kd)
        print(
            f"{'kaggle/data':<24} {du_map['kaggle/data']:>8} {ks['files']:>7} "
            f"{ks['jsonl_files']:>7} {ks['jsonl_rows']:>14,}"
        )

    summary_path = ROOT / "data" / "processed" / "dedup_summary.json"
    dedup_summary = None
    if summary_path.exists():
        dedup_summary = json.loads(summary_path.read_text(encoding="utf-8"))
        for stage, s in dedup_summary.get("stages", {}).items():
            print(
                f"dedup {stage}: input={s['input_rows']:,} unique={s['unique_rows']:,} "
                f"dup={s['duplicates_dropped']:,} ({s['dup_rate'] * 100:.2f}%)"
            )
        if "combined_unique_rows" in dedup_summary:
            print(
                f"dedup combined: unique={dedup_summary['combined_unique_rows']:,} "
                f"of input={dedup_summary['combined_input_rows']:,} "
                f"dup={dedup_summary['combined_duplicates_dropped']:,} "
                f"({dedup_summary['combined_dup_rate'] * 100:.2f}%)"
            )
    else:
        print("dedup summary: MISSING (run scripts/dedup_corpora.py --mode all)")

    report = build_report(files, du_map, dedup_summary, tracked)
    if not args.no_write:
        report_path = ROOT / args.report
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report, encoding="utf-8")
        print(f"wrote {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
