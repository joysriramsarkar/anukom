"""Inspect FLORES predictions from the Kaggle run."""

import json
import statistics
from collections import Counter

rows = [json.loads(line) for line in open("kaggle/output/predictions.jsonl", encoding="utf-8")]

by_lang = {}
for r in rows:
    by_lang.setdefault(r["src_lang"], []).append(r)

for lang, rs in by_lang.items():
    src_len = statistics.mean(len(r["source"]) for r in rs)
    tgt_len = statistics.mean(len(r["target"]) for r in rs)
    pred_len = statistics.mean(len(r["pred"]) for r in rs)
    empty = sum(1 for r in rs if not r["pred"].strip())
    dup = Counter(r["pred"] for r in rs).most_common(3)
    print(f"\n== {lang}: n={len(rs)}")
    print(f"  avg chars  src={src_len:.0f} tgt={tgt_len:.0f} pred={pred_len:.0f}")
    print(f"  empty preds: {empty}")
    print(f"  most common preds: {dup}")
    for r in rs[:2]:
        print("  SRC :", r["source"][:110])
        print("  TGT :", r["target"][:110])
        print("  PRED:", r["pred"][:110])
