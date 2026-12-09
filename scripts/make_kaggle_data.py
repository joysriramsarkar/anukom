#!/usr/bin/env python3
"""Prepare a small, balanced Kaggle dataset for the first SFT run."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from anukom.data.io import iter_jsonl

OUT = ROOT / "kaggle" / "data"
CAPS = {"en": 60_000, "zh": 15_000, "ja": 15_000, "ko": 10_000}
AVAILABLE = {"en": 600_000, "zh": 77_224, "ja": 133_830, "ko": 80_839}


def unit(row: dict) -> float:
    key = f"{row.get('source','')}\x00{row.get('target','')}".encode("utf-8")
    return int.from_bytes(hashlib.blake2b(key, digest_size=8).digest(), "big") / 2**64


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "eval").mkdir(exist_ok=True)

    src = ROOT / "data" / "processed" / "train_v1_balanced.jsonl"
    kept = Counter()
    with (OUT / "train_100k.jsonl").open("wb") as f:
        for row in iter_jsonl(src):
            lang = row.get("src_lang", "—")
            cap = CAPS.get(lang, 0)
            if cap == 0 or kept[lang] >= cap:
                continue
            if unit(row) > cap / max(AVAILABLE.get(lang, 1), 1):
                continue
            f.write(json.dumps(row, ensure_ascii=False).encode("utf-8") + b"\n")
            kept[lang] += 1
    print("train:", dict(kept), "total", sum(kept.values()))

    # dev: first 2000
    with (ROOT / "data" / "processed" / "dev_v1_small.jsonl").open("rb") as fin, (
        OUT / "dev_2k.jsonl"
    ).open("wb") as fout:
        for i, line in enumerate(fin):
            if i >= 2000:
                break
            fout.write(line)

    # eval: 200 per language
    for lang in ("en", "zh", "ja", "ko"):
        src = ROOT / "data" / "eval" / f"flores_{lang}_devtest.jsonl"
        with src.open("rb") as fin, (OUT / "eval" / f"flores_{lang}_200.jsonl").open("wb") as fout:
            for i, line in enumerate(fin):
                if i >= 200:
                    break
                fout.write(line)

    meta = {
        "title": "Anukom training data v1",
        "id": "joysriramsarkar/anukom-data-v1",
        "licenses": [{"name": "other"}],
        "isPrivate": True,
        "description": "Anukom: balanced 100k en/zh/ja/ko->bn SFT subset + dev + FLORES eval slices.",
    }
    (OUT / "dataset-metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
