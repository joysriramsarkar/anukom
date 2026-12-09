#!/usr/bin/env python3
"""Conservative license tagging for BPCC rows (underlying text rights vary)."""

from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "data" / "interim" / "bpcc_bn.jsonl"


def main() -> None:
    tmp = PATH.with_suffix(".jsonl.tmp")
    n = 0
    with PATH.open("rb") as fin, tmp.open("wb") as fout:
        for line in fin:
            if not line.strip():
                continue
            row = json.loads(line)
            if str(row.get("provenance", "")).startswith("bpcc"):
                row["license_tier"] = "unknown"
            fout.write(json.dumps(row, ensure_ascii=False).encode("utf-8") + b"\n")
            n += 1
    os.replace(tmp, PATH)
    print(f"patched {n:,} rows -> license_tier=unknown")


if __name__ == "__main__":
    main()
