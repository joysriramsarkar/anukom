"""Diagnose the NLLB LoRA predictions."""

import json
import statistics
from collections import Counter

rows = [json.loads(l) for l in open("kaggle/output-nllb/predictions.jsonl", encoding="utf-8")]
by = {}
for r in rows:
    by.setdefault(r["src_lang"], []).append(r)

for lang, rs in by.items():
    empty = sum(1 for r in rs if not r["pred"].strip())
    lens = [len(r["pred"]) for r in rs]
    print(f"\n== {lang}: n={len(rs)} empty={empty} avg_pred_chars={statistics.mean(lens):.0f} max={max(lens)}")
    print("   most common:", Counter(r["pred"][:60] for r in rs).most_common(3))
    for r in rs[:3]:
        print("   SRC :", r["source"][:80].replace("\n", " "))
        print("   PRED:", repr(r["pred"][:80]))
