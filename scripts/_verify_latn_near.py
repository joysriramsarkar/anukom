import json, re
from pathlib import Path
doc = json.loads(Path("data/good quality/bn_ja_all_by_category.json").read_text(encoding="utf-8"))
items = [x for v in doc["categories"].values() for x in v]
by = {x["id"]: x for x in items}

print("=== items with latin words ===")
for x in items:
    bw = re.findall(r"[A-Za-z]{2,}", x["bn"]); jw = re.findall(r"[A-Za-z]{2,}", x["ja"])
    if bw or jw:
        print(f"\nid={x['id']} src={x['source_file']} BN-latin={bw} JA-latin={jw}\n BN: {x['bn']}\n JA: {x['ja']}")

print("\n=== near-dup pairs ===")
for a, b in [(15, 46), (423, 433), (1127, 1134)]:
    for i in (a, b):
        x = by.get(i)
        if x: print(f"\nid={i} src={x['source_file']} sid={x['source_id']}\n BN: {x['bn'][:160]}\n JA: {x['ja'][:160]}")
    print("---")

print("\n=== casual よ/ね sample ===")
for i in (69, 241, 881):
    x = by.get(i)
    if x: print(f"\nid={i} src={x['source_file']}\n BN: {x['bn']}\n JA: {x['ja']}")
