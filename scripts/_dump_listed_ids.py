import json
from pathlib import Path

doc = json.loads(Path("data/good quality/bn_ja_all_by_category.json").read_text(encoding="utf-8"))
items = [x for v in doc["categories"].values() for x in v]
by = {x["id"]: x for x in items}

IDS = [44,48,115,154,163,179,181,231,318,323,326,327,328,331,334,349,351,354,356,358,361,376,475,527,528,552,563,580,611,678,682,690,692,699,709,752,788,817,823,827,1066,1097,1099,1137,1138,1141,1145,1161,1166,1167,1174,1178,1183,
31,36,39,41,42,43,50,53,54,55,79,80,111,114,144,150,155,156,182,239,285,316,317,319,330,337,345,357,363,413,505,568,570,573,607,693,786,789,798,807,808,844,846,848,954,1018,1056,1085,1149,1172,1177,
230,236,343,660,841,1168,1169,1170,1180,
102,306,905,908,982,1017,1144,
180,260,282,294,300,406,481,522,879,895,901,903,914,966,971,1003,1009,1010,1121,
1109,1110]
seen = set()
for i in IDS:
    if i in seen: continue
    seen.add(i)
    x = by[i]
    print(f"\nid={i} src={x['source_file']} sid={x['source_id']} cat={x['category']} srccat={x['source_category']}")
    print(f" BN: {x['bn']}")
    print(f" JA: {x['ja']}")
print(f"\nUNIQUE IDS: {len(seen)}")
