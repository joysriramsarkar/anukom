import collections
import json
from pathlib import Path

BASE = Path("data/good quality")
OUT = BASE / "bn_ja_all_by_category.json"

for p in sorted(BASE.glob("*.json")):
    if p == OUT:
        print(f"== {p.name}  [MERGED OUTPUT - skip as source]")
        continue
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"== {p.name}  PARSE ERROR: {e}")
        continue
    if isinstance(data, dict):
        items = data.get("items", [])
        top = f"dict keys={list(data.keys())} meta_total={data.get('total')}"
    elif isinstance(data, list):
        items = data
        top = f"list len={len(data)}"
    else:
        print(f"== {p.name}  unexpected type {type(data)}")
        continue
    print(f"\n== {p.name}  ({top}) items={len(items)}")
    if items and isinstance(items[0], dict):
        print("  keys:", dict(collections.Counter(tuple(sorted(i.keys())) for i in items)))
        ids = [i.get("id") for i in items if "id" in i]
        if ids:
            print(f"  id range {min(ids)}-{max(ids)} unique={len(set(ids))} missing_sample={[x for x in range(min(ids), max(ids)+1) if x not in set(ids)][:8]}")
        cats = collections.Counter(i.get("category") for i in items)
        print("  categories:", dict(cats))
        print("  sample[0]:", json.dumps(items[0], ensure_ascii=False)[:400])
        if len(items) > 1:
            print("  sample[1]:", json.dumps(items[1], ensure_ascii=False)[:300])
    else:
        print("  first:", str(items[0])[:300] if items else "EMPTY")
