#!/usr/bin/env python3
"""Build a deduplicated train/dev mix from cleaned interim JSONL files.

Policies:
  research : open + attribution + sharealike + nc + unknown
  release  : open + attribution + sharealike (NC/unknown excluded)

Example:
  python scripts/build_train_mix.py --policy research --out data/processed/research_v0
  python scripts/build_train_mix.py --policy release  --out data/processed/release_v0
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anukom.data.dedup import pair_hash
from anukom.data.io import iter_jsonl

ROOT = Path(__file__).resolve().parents[1]
POLICIES = {
    "research": {"open", "attribution", "sharealike", "nc", "unknown", None},
    "release": {"open", "attribution", "sharealike"},
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", default="data/interim/**/*.jsonl")
    ap.add_argument("--policy", choices=sorted(POLICIES), default="research")
    ap.add_argument("--out", default="data/processed/research_v0")
    ap.add_argument("--max-per-corpus", type=int, default=2_000_000)
    ap.add_argument("--max-total", type=int, default=0)
    ap.add_argument("--dev-per-mille", type=int, default=20)
    ap.add_argument("--include-mono", action="store_true", help="also read monolingual rows (skipped by default)")
    ap.add_argument("--exclude", default="", help="comma-separated path substrings to exclude")
    args = ap.parse_args()

    allowed = POLICIES[args.policy]
    files = sorted(f for f in ROOT.glob(args.glob) if f.stat().st_size > 0)
    if not args.include_mono:
        files = [f for f in files if "mono" not in f.parts]
    excludes = [x.strip() for x in args.exclude.split(",") if x.strip()]
    if excludes:
        files = [
            f for f in files
            if not any(x in str(f.relative_to(ROOT)) for x in excludes)
        ]
    out_prefix = ROOT / args.out
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    train_path = out_prefix.with_name(out_prefix.name + "_train.jsonl")
    dev_path = out_prefix.with_name(out_prefix.name + "_dev.jsonl")

    seen: set[int] = set()
    stats: Counter[str] = Counter()
    tier_stats: Counter[str] = Counter()
    domain_stats: Counter[str] = Counter()
    train_n = dev_n = 0
    skipped_tier = 0

    with train_path.open("wb") as ftr, dev_path.open("wb") as fdev:
        import orjson

        for path in files:
            corpus = path.stem
            kept = 0
            print(f"\n{path}")
            for row in iter_jsonl(path):
                if "source" not in row or "target" not in row:
                    continue
                tier = row.get("license_tier")
                if tier not in allowed:
                    skipped_tier += 1
                    continue
                if args.max_per_corpus and kept >= args.max_per_corpus:
                    break
                h = pair_hash(row["source"], row["target"])
                if h in seen:
                    continue
                seen.add(h)
                kept += 1
                if args.max_total and train_n + dev_n >= args.max_total:
                    break
                if h % 1000 < args.dev_per_mille:
                    fdev.write(orjson.dumps(row, option=orjson.OPT_APPEND_NEWLINE))
                    dev_n += 1
                else:
                    ftr.write(orjson.dumps(row, option=orjson.OPT_APPEND_NEWLINE))
                    train_n += 1
                stats[corpus] += 1
                tier_stats[str(tier)] += 1
                domain_stats[row.get("domain", "—")] += 1
            print(f"  kept {kept:,}")
            if args.max_total and train_n + dev_n >= args.max_total:
                break

    summary = {
        "policy": args.policy,
        "train": str(train_path.relative_to(ROOT)),
        "dev": str(dev_path.relative_to(ROOT)),
        "train_rows": train_n,
        "dev_rows": dev_n,
        "skipped_tier": skipped_tier,
        "by_corpus": dict(stats.most_common()),
        "by_tier": dict(tier_stats.most_common()),
        "by_domain": dict(domain_stats.most_common()),
    }
    (out_prefix.with_name(out_prefix.name + "_summary.json")).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nDONE train={train_n:,} dev={dev_n:,} skipped_tier={skipped_tier:,}")
    print(json.dumps(summary["by_tier"], ensure_ascii=False))


if __name__ == "__main__":
    main()
