import json
from pathlib import Path

doc = json.loads(Path("data/good quality/bn_ja_all_by_category.json").read_text(encoding="utf-8"))
items = [x for v in doc["categories"].values() for x in v]
by = {x["id"]: x for x in items}
print("total:", len(items))
for i in [27, 418, 1056, 1084, 1158, 188, 226, 1067, 1104, 1180]:
    x = by[i]
    print(f"\nid={i} src={x['source_file']} sid={x['source_id']} srccat={x['source_category']}")
    print(f" BN: {x['bn']}")
    print(f" JA: {x['ja']}")
