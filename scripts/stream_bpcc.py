#!/usr/bin/env python3
"""Stream a BPCC en→bn subset into cleaned Anukom JSONL.

BPCC is gated but huge (132 GB). We stream the `ben_Beng` split and keep only
English→Bengali rows, so nothing near the full archive is downloaded.

Example:
  python scripts/stream_bpcc.py --configs bpcc-seed-latest,daily \
      --max-pairs 2000000 --out data/interim/bpcc_bn.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from datasets import load_dataset

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anukom.data.clean import FilterConfig, filter_pair
from anukom.data.dedup import pair_hash
from anukom.data.normalize import normalize_text

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", default="bpcc-seed-latest,daily")
    ap.add_argument("--split", default="ben_Beng")
    ap.add_argument("--out", default="data/interim/bpcc_bn.jsonl")
    ap.add_argument("--max-pairs", type=int, default=2_000_000)
    ap.add_argument("--license", default="CC-BY-4.0 (BPCC packaging; verify source)")
    ap.add_argument("--license-tier", default="attribution")
    ap.add_argument("--lid", action="store_true")
    args = ap.parse_args()

    lid = None
    if args.lid:
        from anukom.data.langid import LangId

        lid = LangId()

    cfg = FilterConfig()
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    reasons: Counter[str] = Counter()
    seen: set[int] = set()
    kept = 0
    seen_rows = 0

    with out_path.open("wb") as f:
        import orjson

        for config in [c.strip() for c in args.configs.split(",") if c.strip()]:
            print(f"\n=== BPCC config={config} split={args.split}")
            ds = load_dataset("ai4bharat/BPCC", name=config, split=args.split, streaming=True)
            for row in ds:
                seen_rows += 1
                if row.get("src_lang") not in (None, "eng_Latn", "en"):
                    reasons["not_english_source"] += 1
                    continue
                src = normalize_text(row.get("src") or "")
                tgt = normalize_text(row.get("tgt") or "")
                ok, reason = filter_pair(src, tgt, src_lang="en", tgt_lang="bn", lid=lid, cfg=cfg)
                if not ok:
                    reasons[reason] += 1
                    continue
                key = pair_hash(src, tgt)
                if key in seen:
                    reasons["duplicate"] += 1
                    continue
                seen.add(key)
                kept += 1
                rec = {
                    "id": f"bpcc-{config}-{kept}",
                    "src_lang": "en",
                    "tgt_lang": "bn",
                    "source": src,
                    "target": tgt,
                    "domain": "mixed",
                    "style": "simple",
                    "provenance": f"bpcc:{config}",
                    "license": args.license,
                    "license_tier": args.license_tier,
                    "split": "train",
                }
                f.write(orjson.dumps(rec, option=orjson.OPT_APPEND_NEWLINE))
                if kept % 200_000 == 0:
                    print(f"  kept {kept:,} / seen {seen_rows:,}", flush=True)
                if args.max_pairs and kept >= args.max_pairs:
                    break
            if args.max_pairs and kept >= args.max_pairs:
                break

    summary = {
        "out": args.out,
        "kept": kept,
        "seen": seen_rows,
        "configs": args.configs,
        "rejected": dict(reasons.most_common(40)),
    }
    out_path.with_suffix(".summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nDONE {kept:,} pairs (seen {seen_rows:,}) -> {out_path}")
    print(json.dumps(summary["rejected"], ensure_ascii=False, indent=2)[:2000])


if __name__ == "__main__":
    main()
