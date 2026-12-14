import collections
import hashlib
import json
from pathlib import Path

BASE = Path("data/good quality")
OUT = BASE / "bn_ja_all_by_category.json"

def load(p):
    d = json.loads(p.read_text(encoding="utf-8"))
    return d["items"] if isinstance(d, dict) else d

print("--- Qwen 600-699 duplicate check ---")
q1 = BASE / "Qwen_json_20261214_qqpcpdhfj.json"
q2 = BASE / "Qwen_json_20261214_r7rj4lptz.json"
for p in (q1, q2):
    print(p.name, hashlib.sha256(p.read_bytes()).hexdigest()[:16], p.stat().st_size)
print("byte-identical:", q1.read_bytes() == q2.read_bytes())

print("\n--- damaged file: Qwen_json_20261214_tdbc3ewao.json ---")
raw = (BASE / "Qwen_json_20261214_tdbc3ewao.json").read_text(encoding="utf-8", errors="replace")
print("chars:", len(raw))
print("HEAD:", raw[:300].replace("\n", " "))
print("TAIL:", raw[-400:].replace("\n", " "))
# try incremental raw_decode salvage of {...} objects
salvaged = []
i = 0
dec = json.JSONDecoder()
while True:
    j = raw.find("{", i)
    if j < 0:
        break
    try:
        obj, end = dec.raw_decode(raw[j:])
    except json.JSONDecodeError:
        i = j + 1
        continue
    if isinstance(obj, dict) and "bn" in obj and "ja" in obj:
        salvaged.append(obj)
    i = j + end
print("salvaged objects with bn+ja:", len(salvaged))
if salvaged:
    ids = [o.get("id") for o in salvaged]
    print("id range:", min(ids), max(ids), "unique:", len(set(ids)))
    print("categories sample:", collections.Counter(o.get("category") for o in salvaged).most_common(3))
    print("first:", json.dumps(salvaged[0], ensure_ascii=False)[:250])
    print("last:", json.dumps(salvaged[-1], ensure_ascii=False)[:250])

print("\n--- cross-file exact (bn,ja) pair overlaps ---")
files = {}
for p in sorted(BASE.glob("*.json")):
    if p == OUT or p.name.endswith("tdbc3ewao.json"):
        continue
    try:
        files[p.name] = load(p)
    except Exception as e:
        print("skip", p.name, e)
pair_files = collections.defaultdict(set)
bn_files = collections.defaultdict(set)
for name, items in files.items():
    for x in items:
        pair_files[(x["bn"], x["ja"])].add(name)
        bn_files[x["bn"]].add(name)
multi_pair = {k: v for k, v in pair_files.items() if len(v) > 1}
multi_bn = {k: v for k, v in bn_files.items() if len(v) > 1}
print("exact (bn,ja) pairs in >1 file:", len(multi_pair))
for k, v in list(multi_pair.items())[:5]:
    print("  ", v, k[0][:40])
print("bn texts in >1 file (any ja):", len(multi_bn))
for k, v in list(multi_bn.items())[:8]:
    print("  ", v, k[:50])

print("\n--- per-file quick anomaly scan (new files) ---")
def scripts(s):
    b = sum(1 for c in s if 0x0980 <= ord(c) <= 0x09FF)
    j = sum(1 for c in s if 0x3040 <= ord(c) <= 0x30FF or 0x4E00 <= ord(c) <= 0x9FFF)
    return b, j
for name, items in files.items():
    bad = sum(1 for x in items if scripts(x["bn"])[0] < len(x["bn"]) * 0.5 or scripts(x["ja"])[1] < 10)
    empty = sum(1 for x in items if not x["bn"].strip() or not x["ja"].strip())
    ratios = [len(x["ja"]) / max(len(x["bn"]), 1) for x in items]
    print(f"{name}: n={len(items)} script_bad={bad} empty={empty} ratio_min={min(ratios):.2f} ratio_max={max(ratios):.2f}")
