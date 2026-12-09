#!/usr/bin/env python3
"""Backfill license metadata in OPUS interim JSONL files from the catalog."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import orjson
import yaml

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "manifests" / "sources.yaml"
INTERIM = ROOT / "data" / "interim" / "opus"


def main() -> None:
    data = yaml.safe_load(CATALOG.read_text(encoding="utf-8"))
    meta = {}
    for s in data["sources"]:
        name = (s.get("name") or "").replace(" en-bn", "").split(" (")[0]
        meta[name] = s
        meta[s["id"]] = s

    for path in sorted(INTERIM.glob("*.jsonl")):
        corpus = path.stem
        s = meta.get(corpus)
        if not s:
            print(f"skip {path.name}: no catalog entry")
            continue
        tmp = path.with_suffix(".jsonl.tmp")
        n = 0
        with path.open("rb") as fin, tmp.open("wb") as fout:
            for line in fin:
                if not line.strip():
                    continue
                row = orjson.loads(line)
                row["license"] = s.get("license")
                row["license_tier"] = s.get("license_tier")
                fout.write(orjson.dumps(row, option=orjson.OPT_APPEND_NEWLINE))
                n += 1
        os.replace(tmp, path)
        print(f"{path.name}: {n:,} rows -> {s.get('license')} ({s.get('license_tier')})")


if __name__ == "__main__":
    main()
