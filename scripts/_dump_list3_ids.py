import json
from pathlib import Path

doc = json.loads(Path("data/good quality/bn_ja_all_by_category.json").read_text(encoding="utf-8"))
items = [x for v in doc["categories"].values() for x in v]
by = {x["id"]: x for x in items}

IDS = [31,39,45,46,61,115,116,260,282,294,300,321,326,354,355,364,406,808,847,1003,1009,1109,1110,1146,
1,3,22,41,5,23,372,27,32,42,43,44,54,83,91,113,88,97,154,179,243,352,264,276,337,519,635,896,903,957,1085,1178]
seen = set()
for i in IDS:
    if i in seen: continue
    seen.add(i)
    x = by[i]
    print(f"\nid={i} src={x['source_file']} sid={x['source_id']} srccat={x['source_category']}")
    print(f" BN: {x['bn']}")
    print(f" JA: {x['ja']}")
print(f"\nUNIQUE IDS: {len(seen)}")
