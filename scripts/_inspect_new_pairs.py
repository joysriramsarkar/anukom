import collections
import json
from pathlib import Path

new_path = Path("data/good quality/bn_ja_pairs_1001_1300.json")
raw = json.loads(new_path.read_text(encoding="utf-8"))
items = raw["items"] if isinstance(raw, dict) else raw
print("new file type:", type(raw).__name__, "| items:", len(items))
print("keys:", collections.Counter(tuple(sorted(x.keys())) for x in items))
ids = [x.get("id") for x in items]
print("id range:", min(ids), "-", max(ids), "unique:", len(set(ids)), "missing:", [i for i in range(min(ids), max(ids) + 1) if i not in set(ids)][:10])
print("categories:", dict(collections.Counter(x.get("category") for x in items)))
for x in items[:3]:
    print("\nSAMPLE:", json.dumps(x, ensure_ascii=False)[:500])

doc = json.loads(Path("data/good quality/bn_ja_all_by_category.json").read_text(encoding="utf-8"))
main = [r for v in doc["categories"].values() for r in v]
print("\nmain meta total:", doc.get("total"), "| actual records:", len(main), "| categories:", len(doc["categories"]))
main_bn = {r["bn"] for r in main}
main_pair = {(r["bn"], r["ja"]) for r in main}
new_bn = [x["bn"] for x in items]
print("new bn already in main:", sum(1 for b in new_bn if b in main_bn))
print("new exact pairs already in main:", sum(1 for x in items if (x["bn"], x["ja"]) in main_pair))
print("new unique bn:", len(set(new_bn)), "| new unique ja:", len({x['ja'] for x in items}))

def sc(s):
    b = sum(1 for c in s if 0x0980 <= ord(c) <= 0x09FF)
    j = sum(1 for c in s if 0x3040 <= ord(c) <= 0x30FF or 0x4E00 <= ord(c) <= 0x9FFF)
    return b, j
bad = [x["id"] for x in items if sc(x["bn"])[0] < len(x["bn"]) * 0.5 or sc(x["ja"])[1] < 10 or not x["bn"].strip() or not x["ja"].strip()]
print("script/empty anomalies in new:", bad[:20], "count", len(bad))
import statistics
bl = [len(x["bn"]) for x in items]; jl = [len(x["ja"]) for x in items]
print(f"bn chars med={statistics.median(bl):.0f} min={min(bl)} max={max(bl)} | ja med={statistics.median(jl):.0f} min={min(jl)} max={max(jl)}")
print("bn sentence end avg:", round(statistics.mean([x['bn'].count('।') for x in items]), 2),
      "| ja:", round(statistics.mean([x['ja'].count('。') for x in items]), 2))
