"""Merge bn_ja_pairs_1001_1300.json (300 new pairs) into the main corpus file.

Existing records (ids 1-1182) are untouched and keep their ids; the new
pairs are appended under a new final category সামাজিক মাধ্যম ও প্রযুক্তি
with ids 1183-1482. Line-ending style of the existing file is preserved.
"""

import collections
import json
from pathlib import Path

MAIN = Path("data/good quality/bn_ja_all_by_category.json")
NEW = Path("data/good quality/bn_ja_pairs_1001_1300.json")
UNIFIED = "সামাজিক মাধ্যম ও প্রযুক্তি"

raw_bytes = MAIN.read_bytes()
newline = "\r\n" if raw_bytes.count(b"\r\n") > raw_bytes.count(b"\n") - raw_bytes.count(b"\r\n") else "\n"
print("newline style:", repr(newline))

doc = json.loads(raw_bytes.decode("utf-8"))
existing = [r for v in doc["categories"].values() for r in v]
before = {(r["bn"], r["ja"]) for r in existing}
assert len(existing) == 1182 and doc["total"] == 1182
max_id = max(r["id"] for r in existing)

new_items = json.loads(NEW.read_text(encoding="utf-8"))
new_items = new_items["items"] if isinstance(new_items, dict) else new_items
assert len(new_items) == 300
assert not any((x["bn"], x["ja"]) in before for x in new_items), "exact pair overlap!"

out_items = []
nid = max_id
for x in new_items:
    nid += 1
    out_items.append({
        "id": nid,
        "category": UNIFIED,
        "bn": x["bn"],
        "ja": x["ja"],
        "source_category": x["category"],
        "source_file": "bn_ja_pairs_1001_1300.json",
        "source_id": x["id"],
        "source_block": None,
    })

doc["categories"][UNIFIED] = out_items
all_items = [r for v in doc["categories"].values() for r in v]
assert [r["id"] for r in all_items] == list(range(1, nid + 1))
# existing records untouched (content-wise)
for old_r, new_r in zip(existing, all_items[:1182]):
    assert (old_r["bn"], old_r["ja"], old_r["id"]) == (new_r["bn"], new_r["ja"], new_r["id"])

doc["total"] = nid
doc["unique_bn"] = len({r["bn"] for r in all_items})
doc["unique_ja"] = len({r["ja"] for r in all_items})
doc["sources"] = list(doc.get("sources", [])) + [{
    "file": "bn_ja_pairs_1001_1300.json", "raw_items": 300, "kept": 300,
    "deduped_exact_pairs": 0, "salvaged_from_truncated_json": False,
}]
print("existing meta keys:", list(doc.keys()))
for c in sorted({x["category"] for x in new_items}):
    doc.setdefault("category_map", {})[c] = UNIFIED
doc["description"] = (
    "data/good quality/ ফোল্ডারের সব বাংলা-জাপানি জোড়া এক ফাইলে, "
    "একীভূত ক্যাটাগরি অনুযায়ী সাজানো। প্রতিটি রেকর্ডে মূল ক্যাটাগরি, "
    "উৎস ফাইল ও উৎস id সংরক্ষিত আছে। হুবহু একই (বাংলা, জাপানি) জোড়া "
    "একবারই রাখা হয়েছে। ২০২৬-১২-১৪-এ bn_ja_pairs_1001_1300.json-এর "
    "৩০০ জোড়া (সামাজিক মাধ্যম ও প্রযুক্তি) যুক্ত করা হয়েছে; মোট ১৪৮২ জোড়া।"
)

text = json.dumps(doc, ensure_ascii=False, indent=2)
if newline == "\r\n":
    text = text.replace("\n", "\r\n")
MAIN.write_text(text, encoding="utf-8")
print(f"merged: total={nid} unique_bn={doc['unique_bn']} unique_ja={doc['unique_ja']} new_category_count={len(out_items)}")
print("source categories:", dict(collections.Counter(x['category'] for x in new_items)))
