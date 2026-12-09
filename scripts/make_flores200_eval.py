#!/usr/bin/env python3
"""Build aligned JSONL eval files from the public FLORES-200 tarball.

FLORES-200 is the public fallback until FLORES+ gating is resolved.
Layout: data/eval/flores200/flores200_dataset/{dev,devtest}/<code>.<split>
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGS = {"en": "eng_Latn", "zh": "zho_Hans", "ja": "jpn_Jpan", "ko": "kor_Hang"}


def read_lines(path: Path) -> list[str]:
    return [line.rstrip("\n") for line in path.open(encoding="utf-8")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/eval/flores200/flores200_dataset")
    ap.add_argument("--out", default="data/eval")
    args = ap.parse_args()

    base = ROOT / args.input
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)

    for split in ("dev", "devtest"):
        bn = read_lines(base / split / f"ben_Beng.{split}")
        print(f"{split}: bn={len(bn)}")
        for short, code in LANGS.items():
            src = read_lines(base / split / f"{code}.{split}")
            if len(src) != len(bn):
                print(f"  WARN {short}: {len(src)} vs {len(bn)}")
            n = min(len(src), len(bn))
            path = out / f"flores200_{short}_{split}.jsonl"
            with path.open("w", encoding="utf-8") as f:
                for i in range(n):
                    f.write(
                        json.dumps(
                            {
                                "id": f"flores200-{split}-{short}-{i}",
                                "src_lang": short,
                                "tgt_lang": "bn",
                                "source": src[i],
                                "target": bn[i],
                                "split": split,
                                "provenance": "flores200",
                                "license": "CC-BY-SA-4.0",
                                "license_tier": "sharealike",
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
            print(f"  {path.relative_to(ROOT)}: {n}")


if __name__ == "__main__":
    main()
