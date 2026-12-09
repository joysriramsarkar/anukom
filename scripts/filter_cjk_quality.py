#!/usr/bin/env python3
"""Stricter post-filter for mined CJK→bn corpora.

The first pass keeps volume; this pass removes obvious corruption
(missing spaces, mixed scripts, degenerate repetition) before training.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anukom.data.dedup import pair_hash
from anukom.data.normalize import bengali_ratio, latin_ratio, word_count

ROOT = Path(__file__).resolve().parents[1]
IN = ROOT / "data" / "interim" / "opus_cjk"
OUT = ROOT / "data" / "interim" / "opus_cjk_clean"
LATIN_WORD = re.compile(r"[A-Za-z]{2,}")


def good(row: dict) -> tuple[bool, str]:
    s, t = row["source"], row["target"]
    wc = word_count(t)
    if wc < 3:
        return False, "too_short"
    if wc > 70:
        return False, "too_long"
    if bengali_ratio(t) < 0.90:
        return False, "low_bengali"
    if latin_ratio(t) > 0.10:
        return False, "too_much_latin"
    chars = len(t.replace(" ", ""))
    avg_word = chars / max(wc, 1)
    if avg_word < 2.2 or avg_word > 12:
        return False, "avg_word_len"
    if len(t) > 25 and t.count(" ") / len(t) < 0.035:
        return False, "missing_spaces"
    if re.search(r"(.)\1{4,}", t):
        return False, "char_repeat"
    if len(LATIN_WORD.findall(t)) > 3:
        return False, "latin_words"
    return True, "ok"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-per-file", type=int, default=0)
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    summary = []
    for path in sorted(IN.glob("*.jsonl")):
        reasons: Counter[str] = Counter()
        seen: set[int] = set()
        kept = 0
        out_path = OUT / path.name
        with path.open("rb") as fin, out_path.open("wb") as fout:
            for line in fin:
                if not line.strip():
                    continue
                row = json.loads(line)
                ok, reason = good(row)
                if not ok:
                    reasons[reason] += 1
                    continue
                h = pair_hash(row["source"], row["target"])
                if h in seen:
                    reasons["duplicate"] += 1
                    continue
                seen.add(h)
                fout.write(json.dumps(row, ensure_ascii=False).encode("utf-8") + b"\n")
                kept += 1
                if args.max_per_file and kept >= args.max_per_file:
                    break
        summary.append({"file": path.name, "kept": kept, "rejected": dict(reasons.most_common(10))})
        print(f"{path.name}: {kept:,} kept; {dict(reasons.most_common(5))}")

    (OUT / "_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDONE {sum(s['kept'] for s in summary):,} rows -> {OUT}")


if __name__ == "__main__":
    main()
