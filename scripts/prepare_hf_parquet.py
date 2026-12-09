#!/usr/bin/env python3
"""Clean a Hugging Face parquet dataset into Anukom JSONL.

Example (Samanantar bn, cap 1.5M kept pairs):
  python scripts/prepare_hf_parquet.py \
      --glob 'data/raw/samanantar/bn/*.parquet' \
      --out data/interim/samanantar_bn.jsonl \
      --src-col src --tgt-col tgt --src-lang en \
      --license CC-BY-NC-4.0 --license-tier nc --provenance samanantar \
      --max-pairs 1500000
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anukom.data.clean import FilterConfig, filter_pair
from anukom.data.dedup import pair_hash
from anukom.data.normalize import normalize_text

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--src-col", default="src")
    ap.add_argument("--tgt-col", default="tgt")
    ap.add_argument("--src-lang", default="en")
    ap.add_argument("--tgt-lang", default="bn")
    ap.add_argument("--domain", default="mixed")
    ap.add_argument("--license", default=None)
    ap.add_argument("--license-tier", default=None)
    ap.add_argument("--provenance", default="public_bitext")
    ap.add_argument("--max-pairs", type=int, default=0)
    ap.add_argument("--batch-size", type=int, default=100_000)
    ap.add_argument("--min-ratio", type=float, default=0.5)
    ap.add_argument("--max-ratio", type=float, default=2.0)
    ap.add_argument("--lid", action="store_true")
    args = ap.parse_args()

    files = sorted(ROOT.glob(args.glob))
    if not files:
        raise SystemExit(f"no files matched: {args.glob}")

    lid = None
    if args.lid:
        from anukom.data.langid import LangId

        lid = LangId()

    cfg = FilterConfig(min_ratio=args.min_ratio, max_ratio=args.max_ratio)
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)

    reasons: Counter[str] = Counter()
    seen: set[int] = set()
    kept = 0
    seen_rows = 0

    print(f"files: {len(files)}")
    with out_path.open("wb") as fout:
        import orjson

        for path in files:
            pf = pq.ParquetFile(path)
            print(f"\n{path} ({pf.metadata.num_rows:,} rows)")
            for batch in pf.iter_batches(batch_size=args.batch_size, columns=[args.src_col, args.tgt_col]):
                d = batch.to_pydict()
                for src_raw, tgt_raw in zip(d[args.src_col], d[args.tgt_col]):
                    seen_rows += 1
                    src = normalize_text(src_raw or "")
                    tgt = normalize_text(tgt_raw or "")
                    ok, reason = filter_pair(
                        src, tgt, src_lang=args.src_lang, tgt_lang=args.tgt_lang, lid=lid, cfg=cfg
                    )
                    if not ok:
                        reasons[reason] += 1
                        continue
                    key = pair_hash(src, tgt)
                    if key in seen:
                        reasons["duplicate"] += 1
                        continue
                    seen.add(key)
                    kept += 1
                    row = {
                        "id": f"{args.provenance}-{kept}",
                        "src_lang": args.src_lang,
                        "tgt_lang": args.tgt_lang,
                        "source": src,
                        "target": tgt,
                        "domain": args.domain,
                        "style": "simple",
                        "provenance": args.provenance,
                        "license": args.license,
                        "license_tier": args.license_tier,
                        "split": "train",
                    }
                    fout.write(orjson.dumps(row, option=orjson.OPT_APPEND_NEWLINE))
                    if kept % 200_000 == 0:
                        print(f"  kept {kept:,} / seen {seen_rows:,}", flush=True)
                    if args.max_pairs and kept >= args.max_pairs:
                        break
                if args.max_pairs and kept >= args.max_pairs:
                    break
            if args.max_pairs and kept >= args.max_pairs:
                break

    summary = {
        "out": args.out,
        "kept": kept,
        "seen": seen_rows,
        "rejected": dict(reasons.most_common()),
        "max_pairs": args.max_pairs,
    }
    (out_path.with_suffix(out_path.suffix + ".summary.json")).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nDONE {out_path}: {kept:,} pairs (seen {seen_rows:,})")
    print(json.dumps(summary["rejected"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
