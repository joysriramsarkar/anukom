import json
from pathlib import Path

p = Path("data/good quality/bn_ja_all_by_category.json")
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") - raw.count(b"\r\n")
doc = json.loads(raw.decode("utf-8"))
extra = doc.pop("category_map", {})
doc.setdefault("exact_category_map", {}).update(extra)
text = json.dumps(doc, ensure_ascii=False, indent=2)
if crlf:
    text = text.replace("\n", "\r\n")
p.write_text(text, encoding="utf-8")
print("category_map merged into exact_category_map:", extra)
print("keys:", list(doc.keys()), "total:", doc["total"])
