import json
from pathlib import Path
doc = json.loads(Path("data/good quality/bn_ja_all_by_category.json").read_text(encoding="utf-8"))
by = {x["id"]: x for v in doc["categories"].values() for x in v}
for i in (115, 331, 351, 505, 682, 1183):
    x = by[i]
    print(f"\nid={i}\n BN: {x['bn']}\n JA: {x['ja']}")
