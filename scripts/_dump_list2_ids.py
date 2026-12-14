import json
from pathlib import Path

doc = json.loads(Path("data/good quality/bn_ja_all_by_category.json").read_text(encoding="utf-8"))
items = [x for v in doc["categories"].values() for x in v]
by = {x["id"]: x for x in items}

IDS = [163,323,327,552,788,1161,48,1124,580,148,139,823,52,400,819,27,372,211,709,787,1158,1178,
39,182,5,6,36,1064,331,
44,50,41,55,115,848,1172,1177,375,377,76,957,262,276,22,23,919,563,326,246,320,243,352,351,361,692,1166]
seen = set()
for i in IDS:
    if i in seen: continue
    seen.add(i)
    x = by[i]
    print(f"\nid={i} src={x['source_file']} sid={x['source_id']} srccat={x['source_category']}")
    print(f" BN: {x['bn']}")
    print(f" JA: {x['ja']}")
print(f"\nUNIQUE IDS: {len(seen)}")
