"""Peek at the Kaggle 100k training subset to judge pair quality."""

import json
import random
from collections import Counter

rows = [json.loads(line) for line in open("kaggle/data/train_100k.jsonl", encoding="utf-8")]
print("rows", len(rows))
print("keys", sorted(rows[0]))
print("by src_lang", Counter(r.get("src_lang") for r in rows))
print("by provenance", Counter(r.get("provenance") for r in rows).most_common(12))

random.seed(0)
for r in random.sample(rows, 8):
    print("\n---", r.get("src_lang"), "|", r.get("provenance"))
    print("SRC :", r["source"][:150].replace("\n", " "))
    print("TGT :", r["target"][:150].replace("\n", " "))
