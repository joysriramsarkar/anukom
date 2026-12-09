#!/usr/bin/env python3
"""Download the evaluation sets for Anukom.

Gated datasets need a Hugging Face token with accepted terms:
  hf auth login
  # or: export HF_TOKEN=hf_xxx

Sets:
  - FLORES+ dev/devtest for en, zh (cmn_Hans), ja, ko, bn
  - IN22-Gen / IN22-Conv (En→Indic)
  - ALT is downloaded by scripts/download_opus.py (public)
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = str(ROOT / ".venv" / "bin" / "python")
DL = str(ROOT / "scripts" / "download_hf.py")

FLORES_PATTERNS = ",".join(
    f"{split}/{code}.jsonl"
    for split in ("dev", "devtest")
    for code in ("eng_Latn", "cmn_Hans", "jpn_Jpan", "kor_Hang", "ben_Beng")
)


def run(cmd: list[str]) -> int:
    print("\n$", " ".join(cmd), flush=True)
    return subprocess.call(cmd)


def main() -> None:
    rc = run(
        [
            PY,
            DL,
            "--repo",
            "openlanguagedata/flores_plus",
            "--patterns",
            FLORES_PATTERNS,
            "--out",
            "data/eval/flores",
        ]
    )
    if rc != 0:
        print("\nFLORES+ download failed (probably gated). See instructions above.", file=sys.stderr)

    for repo, out in (("ai4bharat/IN22-Gen", "data/eval/in22_gen"), ("ai4bharat/IN22-Conv", "data/eval/in22_conv")):
        rc2 = run(
            [
                PY,
                DL,
                "--repo",
                repo,
                "--patterns",
                "data/*.parquet,IN22_benchmark.tar.gz",
                "--out",
                out,
            ]
        )
        if rc2 != 0:
            print(f"\n{repo} download failed (probably gated).", file=sys.stderr)

    print("\nDone. Next: python scripts/make_eval_set.py")


if __name__ == "__main__":
    main()
