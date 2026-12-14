import collections
import json
from pathlib import Path

BASE = Path("data/good quality")
doc = json.loads((BASE / "bn_ja_all_by_category.json").read_text(encoding="utf-8"))
cats = doc["categories"]
items = [x for v in cats.values() for x in v]
print("categories:", len(cats), "| items:", len(items), "| meta total:", doc["total"])
print("ids sequential 1..N:", [x["id"] for x in items] == list(range(1, len(items) + 1)))
print("unique bn:", len({x["bn"] for x in items}), "| unique ja:", len({x["ja"] for x in items}))
print("missing fields:", sum(1 for x in items if not {"id","category","bn","ja","source_category","source_file","source_id"} <= set(x)))
print("empty bn/ja:", sum(1 for x in items if not x["bn"].strip() or not x["ja"].strip()))
def sc(s):
    b = sum(1 for c in s if 0x0980 <= ord(c) <= 0x09FF)
    j = sum(1 for c in s if 0x3040 <= ord(c) <= 0x30FF or 0x4E00 <= ord(c) <= 0x9FFF)
    return b, j
print("script anomalies:", sum(1 for x in items if sc(x["bn"])[0] < len(x["bn"])*0.5 or sc(x["ja"])[1] < 10))
print("sum of category counts == total:", sum(len(v) for v in cats.values()) == doc["total"])

# trap checks
for label in ["বাগান ও অপেক্ষা", "সংগ্রাম ও দৃঢ়তা", "চাঁদ ও জোয়ার", "গান ও স্মৃতি", "জাপানি বাগান ও ধৈর্য"]:
    hits = [(x["category"], x["source_file"]) for x in items if x["source_category"] == label]
    print(f"trap {label!r} -> {hits}")

# dup bn with two ja
c = collections.Counter(x["bn"] for x in items)
print("bn appearing twice:", [k[:30] for k, v in c.items() if v > 1])

print("\nsample record:")
print(json.dumps(items[0], ensure_ascii=False, indent=1)[:600])
print("\nper-source kept (from output):")
print(dict(collections.Counter(x["source_file"] for x in items)))
