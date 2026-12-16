#!/usr/bin/env python3
"""Consolidate every cleaned Anukom corpus into one language-organized folder.

Output tree (data/unified/):
  by_language/en-bn/en_bn.jsonl       canonical unique cleaned en->bn (streamed from dedup outputs)
  by_language/ja-bn/ja_bn.jsonl       canonical unique cleaned ja->bn (OPUS/etc.)
  by_language/ko-bn/ko_bn.jsonl       canonical unique cleaned ko->bn
  by_language/zh-bn/zh_bn.jsonl       canonical unique cleaned zh->bn
  curated/ja-bn/curated_ja_bn.jsonl   merged curated bn-ja good-quality pairs (v2 + all new files)
  snapshots/...                        hardlinks to every cleaned mix/shard currently on disk
  reports/consolidation_manifest.json  counts, sources, duplicate/id-conflict resolution
  README.md

Curated merge rules:
  * v2 canonical (1,482 pairs, ids 1..1482) wins first and keeps its ids.
  * All other *.json files in data/good quality/ (except all_by_category*.json /
    staging / Zone.Identifier) are parsed (supports concatenated JSON arrays).
  * Exact normalized (bn, ja) duplicates are skipped and recorded.
  * Original ids collide across batches (e.g. 1301..1482, 3900..3999), so every
    non-v2 pair gets a fresh sequential canonical id and keeps `orig_id`.
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import re
import shutil
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/unified"
GQ = ROOT / "data/good quality"

DEDUP_FILES = [
    "data/processed/en_bn_dedup.jsonl",
    "data/processed/release_v1_train_clean_dedup.jsonl",
    "data/processed/train_v1_balanced_clean_dedup.jsonl",
]

SNAPSHOT_FILES = [
    # canonical dedup outputs (copied into by_language as well; kept as hardlink snapshots)
    "data/processed/en_bn_dedup.jsonl",
    "data/processed/release_v1_train_clean_dedup.jsonl",
    "data/processed/train_v1_balanced_clean_dedup.jsonl",
    # pre-dedup cleaned mixes / subsets (overlapping views, hardlinked)
    "data/processed/research_v1_train_clean.jsonl",
    "data/processed/release_v1_train_clean.jsonl",
    "data/processed/train_v1_balanced_clean.jsonl",
    "data/processed/train_100k_clean_v2.jsonl",
    "data/processed/train_100k_cjk_filtered.jsonl",
    # cleaned per-source shards merged into en_bn_dedup
    "data/interim/samanantar_bn_clean.jsonl",
    "data/interim/bpcc_bn_clean.jsonl",
]

SUMMARY_FILES = [
    "data/processed/dedup_summary.json",
    "data/processed/large_cleaning_summary.json",
    "data/processed/large_cjk_whitened_summary.json",
    "data/processed/clean_mix_summary.json",
    "data/processed/clean_mix_summary_release.json",
    "data/processed/clean_mix_summary_research_balanced.json",
    "data/processed/public_open_summary.json",
    "data/processed/synthetic_clean_summary.json",
]


def norm_text(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"\s+", " ", s).strip()


def load_json_objects(path: Path) -> list:
    """Parse a file that may contain one JSON doc or several concatenated JSON docs."""
    s = path.read_text(encoding="utf-8")
    dec = json.JSONDecoder()
    i = 0
    objs = []
    while i < len(s):
        while i < len(s) and s[i].isspace():
            i += 1
        if i >= len(s):
            break
        obj, j = dec.raw_decode(s, i)
        objs.append(obj)
        i = j
    return objs


def extract_pairs(objs: list) -> list[dict]:
    rows: list[dict] = []
    for o in objs:
        if isinstance(o, list):
            rows.extend(x for x in o if isinstance(x, dict) and "bn" in x and "ja" in x)
        elif isinstance(o, dict) and "categories" in o:
            for v in o["categories"].values():
                if isinstance(v, list):
                    rows.extend(x for x in v if isinstance(x, dict) and "bn" in x and "ja" in x)
        elif isinstance(o, dict) and "bn" in o and "ja" in o:
            rows.append(o)
    return rows


def build_curated() -> dict:
    cur_dir = OUT / "curated/ja-bn"
    cur_dir.mkdir(parents=True, exist_ok=True)

    v2 = GQ / "bn_ja_all_by_category_v2.json"
    v2_rows = extract_pairs(load_json_objects(v2))
    v2_rows.sort(key=lambda r: r["id"])

    canonical: list[dict] = []
    seen: dict[tuple[str, str], int] = {}
    dropped_dups: list[dict] = []
    id_conflicts: list[dict] = []

    def add_row(r: dict, origin: str) -> None:
        bn, ja = norm_text(r["bn"]), norm_text(r["ja"])
        key = (bn, ja)
        if key in seen:
            dropped_dups.append({
                "source_file": origin,
                "orig_id": r.get("id"),
                "duplicate_of": seen[key],
                "bn": r["bn"],
                "ja": r["ja"],
                "category": r.get("category"),
            })
            return
        cid = len(canonical) + 1
        seen[key] = cid
        row = {
            "id": cid,
            "orig_id": r.get("id"),
            "category": r.get("category"),
            "source": r["ja"],
            "target": r["bn"],
            "src_lang": "ja",
            "tgt_lang": "bn",
            "bn": r["bn"],
            "ja": r["ja"],
            "source_file": origin,
            "source_dataset": "curated_v2" if origin == "v2" else "curated_new",
            "license": "unknown",
            "license_tier": "unknown",
        }
        if origin == "v2":
            for k in ("source_category", "source_id", "source_block", "verified", "verify_issues"):
                if k in r:
                    row[k] = r[k]
        else:
            if r.get("source_file") is not None:
                row["upstream_source_file"] = r.get("source_file")
            if r.get("source_id") is not None:
                row["upstream_source_id"] = r.get("source_id")
        canonical.append(row)

    # 1) v2 canonical first, preserving ids 1..1482 exactly
    for r in v2_rows:
        add_row(r, "v2")

    # 2) all new curated files
    files = sorted(
        p for p in GQ.glob("*.json")
        if p.is_file()
        and "all_by_category" not in p.name
        and not p.name.endswith("Zone.Identifier")
        and p != v2
    )
    file_stats = []
    orig_id_owners: dict[int, set[tuple[str, str]]] = collections.defaultdict(set)
    for p in files:
        rows = extract_pairs(load_json_objects(p))
        before = len(canonical)
        for r in rows:
            add_row(r, p.name)
            orig_id_owners[r.get("id")].add((norm_text(r["bn"]), norm_text(r["ja"])))
        file_stats.append({
            "file": p.name,
            "input_rows": len(rows),
            "added_canonical": len(canonical) - before,
            "bytes": p.stat().st_size,
        })
        print(f"curated {p.name}: {len(rows)} rows, +{len(canonical)-before} canonical")

    for orig_id, texts in sorted(orig_id_owners.items()):
        if len(texts) > 1:
            id_conflicts.append({
                "orig_id": orig_id,
                "distinct_pairs": len(texts),
                "source_files": sorted({
                    s for s in (x["source_file"] for x in canonical) if s
                }) if False else None,
            })
    # derive conflict sources directly from source files
    id_sources: dict[int, set[str]] = collections.defaultdict(set)
    for p in files:
        for r in extract_pairs(load_json_objects(p)):
            id_sources[r.get("id")].add(p.name)
    conflicts = [
        {"orig_id": i, "source_files": sorted(fs), "distinct_pairs": len(orig_id_owners[i])}
        for i, fs in id_sources.items()
        if len(orig_id_owners[i]) > 1 or len(fs) > 1
    ]
    conflicts.sort(key=lambda x: x["orig_id"])

    jsonl_path = cur_dir / "curated_ja_bn.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as f:
        for r in canonical:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = {
        "canonical_rows": len(canonical),
        "v2_rows": len(v2_rows),
        "new_rows_added": len(canonical) - len(v2_rows),
        "new_files": file_stats,
        "dropped_exact_duplicates": len(dropped_dups),
        "dropped_duplicate_details": dropped_dups,
        "resolved_orig_id_conflicts": conflicts,
        "output": str(jsonl_path.relative_to(ROOT)),
    }
    return stats


def build_by_language() -> dict:
    out_dir = OUT / "by_language"
    out_dir.mkdir(parents=True, exist_ok=True)
    handles: dict[tuple[str, str], object] = {}
    counts: dict[tuple[str, str], int] = collections.Counter()
    sources: dict[tuple[str, str], collections.Counter] = collections.defaultdict(collections.Counter)
    started = time.time()
    for rel in DEDUP_FILES:
        src = ROOT / rel
        with src.open("r", encoding="utf-8") as fin:
            for line in fin:
                if not line.strip():
                    continue
                r = json.loads(line)
                sl, tl = r.get("src_lang"), r.get("tgt_lang")
                key = (sl, tl)
                if key not in handles:
                    pair_dir = out_dir / f"{sl}-{tl}"
                    pair_dir.mkdir(parents=True, exist_ok=True)
                    handles[key] = (pair_dir / f"{sl}_{tl}.jsonl").open("w", encoding="utf-8")
                handles[key].write(line if line.endswith("\n") else line + "\n")
                counts[key] += 1
                sources[key][rel] += 1
        print(f"streamed {rel} -> {dict(counts)} ({time.time()-started:.1f}s)", flush=True)
    for h in handles.values():
        h.close()
    return {
        "counts": {f"{sl}-{tl}": counts[(sl, tl)] for (sl, tl) in sorted(counts)},
        "total": sum(counts.values()),
        "per_source": {
            f"{sl}-{tl}": dict(sources[(sl, tl)]) for (sl, tl) in sorted(counts)
        },
        "files": {
            f"{sl}-{tl}": str((out_dir / f"{sl}-{tl}" / f"{sl}_{tl}.jsonl").relative_to(ROOT))
            for (sl, tl) in sorted(counts)
        },
    }


def link_snapshots() -> list[dict]:
    snap = OUT / "snapshots"
    info = []
    for rel in SNAPSHOT_FILES:
        src = ROOT / rel
        if not src.exists():
            info.append({"source": rel, "exists": False})
            continue
        dst = snap / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists() or dst.is_symlink():
            dst.unlink()
        try:
            os.link(src, dst)
            mode = "hardlink"
        except OSError:
            shutil.copy2(src, dst)
            mode = "copy"
        info.append({
            "source": rel,
            "snapshot": str(dst.relative_to(ROOT)),
            "mode": mode,
            "bytes": src.stat().st_size,
        })
    # summaries copied as small reports
    rep = OUT / "reports"
    rep.mkdir(parents=True, exist_ok=True)
    for rel in SUMMARY_FILES:
        src = ROOT / rel
        if src.exists():
            shutil.copy2(src, rep / src.name)
    return info


def main() -> None:
    # Remove only managed data outputs; keep verification chunks/verdicts for reuse.
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ("by_language", "curated", "snapshots", "reports"):
        p = OUT / name
        if p.exists():
            shutil.rmtree(p)
    (OUT / "reports").mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    curated = build_curated()
    by_lang = build_by_language()
    snaps = link_snapshots()
    manifest = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "canonical_by_language": by_lang,
        "curated_ja_bn": curated,
        "snapshots": snaps,
        "total_canonical_cleaned_pairs": by_lang["total"],
        "total_curated_ja_bn_pairs": curated["canonical_rows"],
        "all_pairs_total": by_lang["total"] + curated["canonical_rows"],
        "seconds": round(time.time() - t0, 1),
    }
    (OUT / "reports/consolidation_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    readme = f"""# Anukom — Unified cleaned data

Generated by `scripts/consolidate_clean_data.py`.

## Structure

| Path | Content | Pairs |
|---|---|---:|
| `by_language/en-bn/en_bn.jsonl` | canonical unique cleaned en→bn (opus + samanantar + bpcc + residual release/balanced) | {by_lang['counts'].get('en-bn', 0):,} |
| `by_language/ja-bn/ja_bn.jsonl` | canonical unique cleaned ja→bn (OPUS/etc.) | {by_lang['counts'].get('ja-bn', 0):,} |
| `by_language/ko-bn/ko_bn.jsonl` | canonical unique cleaned ko→bn | {by_lang['counts'].get('ko-bn', 0):,} |
| `by_language/zh-bn/zh_bn.jsonl` | canonical unique cleaned zh→bn | {by_lang['counts'].get('zh-bn', 0):,} |
| `curated/ja-bn/curated_ja_bn.jsonl` | merged curated bn-ja good-quality pairs (v2 + new files, canonical ids 1..{curated['canonical_rows']}) | {curated['canonical_rows']:,} |
| `snapshots/` | hardlinks to all cleaned mixes/subset snapshots currently on disk | — |
| `reports/consolidation_manifest.json` | full counts, source breakdown, duplicate/ID-conflict resolution | — |

Canonical cleaned total: **{by_lang['total']:,}** pairs across 4 language pairs.
Curated bn-ja total: **{curated['canonical_rows']:,}** pairs ({curated['new_rows_added']} new pairs added from {len(curated['new_files'])} new files; {curated['dropped_exact_duplicates']} exact duplicates skipped; original-ID collisions resolved by fresh canonical ids while preserving `orig_id`).
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")
    print("wrote", OUT)
    print(json.dumps({
        "by_lang": by_lang["counts"],
        "curated": curated["canonical_rows"],
        "dropped_dups": curated["dropped_exact_duplicates"],
        "id_conflicts": len(curated["resolved_orig_id_conflicts"]),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
