#!/usr/bin/env python3
"""Sample a balanced training subset from a large mix.

Example:
  python scripts/sample_train.py \
    --input data/processed/research_v1_train.jsonl \
    --out data/processed/train_v1_balanced.jsonl \
    --per-lang en=500000,zh=300000,ja=300000,ko=300000
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anukom.data.io import iter_jsonl

ROOT = Path(__file__).resolve().parents[1]


def unit(row: dict) -> float:
    key = f"{row.get('source','')}\x00{row.get('target','')}".encode("utf-8")
    return int.from_bytes(hashlib.blake2b(key, digest_size=8).digest(), "big") / 2**64


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-lang", required=True, help="en=500000,zh=300000,...")
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()

    caps = {}
    for part in args.per_lang.split(","):
        k, v = part.split("=")
        caps[k.strip()] = int(v)

    path = ROOT / args.input
    counts = Counter()
    for row in iter_jsonl(path):
        counts[row.get("src_lang", "—")] += 1
    print("available:", dict(counts))

    probs = {lang: min(1.0, caps.get(lang, 0) / max(n, 1)) for lang, n in counts.items()}
    kept = Counter()
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as f:
        import orjson

        for row in iter_jsonl(path):
            lang = row.get("src_lang", "—")
            cap = caps.get(lang, 0)
            if cap == 0:
                continue
            if kept[lang] >= cap:
                continue
            if row.get("provenance") != "human_gold" and unit(row) > probs[lang]:
                continue
            f.write(orjson.dumps(row, option=orjson.OPT_APPEND_NEWLINE))
            kept[lang] += 1

    print("kept:", dict(kept), "total", sum(kept.values()))
    (out_path.with_suffix(".summary.json")).write_text(
        json.dumps({"available": dict(counts), "kept": dict(kept), "caps": caps}, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
