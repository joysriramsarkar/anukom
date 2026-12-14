"""Thorough verification of data/good quality/bn_ja_all_by_category.json (all 1183 pairs)."""

import collections
import json
import random
import re
import statistics
from pathlib import Path

doc = json.loads(Path("data/good quality/bn_ja_all_by_category.json").read_text(encoding="utf-8"))
cats = doc["categories"]
items = [x for v in cats.values() for x in v]
by_id = {x["id"]: x for x in items}
print(f"total={len(items)} categories={len(cats)} meta_total={doc['total']}")

# --- structure ---
bad_fields = [x["id"] for x in items if not {"id","category","bn","ja","source_category","source_file","source_id"} <= set(x)]
print("bad_fields:", bad_fields)
print("ids sequential:", [x["id"] for x in items] == list(range(1, len(items)+1)))
print("empty:", [x["id"] for x in items if not x["bn"].strip() or not x["ja"].strip()])
print("leading/trailing ws:", [x["id"] for x in items if x["bn"] != x["bn"].strip() or x["ja"] != x["ja"].strip()][:20])
print("newline inside:", [x["id"] for x in items if "\n" in x["bn"] or "\n" in x["ja"]])

# --- duplicates ---
cb = collections.Counter(x["bn"] for x in items)
cj = collections.Counter(x["ja"] for x in items)
cp = collections.Counter((x["bn"], x["ja"]) for x in items)
print("dup bn:", [(k[:30], v) for k, v in cb.items() if v > 1])
print("dup ja count:", sum(1 for v in cj.values() if v > 1), "| dup pair count:", sum(1 for v in cp.values() if v > 1))
pref = collections.defaultdict(list)
for x in items:
    pref[x["bn"][:25]].append(x["id"])
print("near-dup bn prefixes:", {k: v for k, v in pref.items() if len(v) > 1})

# --- scripts / latin ---
def script_counts(s):
    b = sum(1 for c in s if 0x0980 <= ord(c) <= 0x09FF)
    j = sum(1 for c in s if 0x3040 <= ord(c) <= 0x30FF or 0x4E00 <= ord(c) <= 0x9FFF)
    return b, j
low_bn = [x["id"] for x in items if script_counts(x["bn"])[0] < len(x["bn"]) * 0.5]
low_ja = [x["id"] for x in items if script_counts(x["ja"])[1] < 10]
print("low bengali script:", low_bn, "| low japanese script:", low_ja)
latin_bn = collections.Counter(w for x in items for w in re.findall(r"[A-Za-z]{2,}", x["bn"]))
latin_ja = collections.Counter(w for x in items for w in re.findall(r"[A-Za-z]{2,}", x["ja"]))
print("latin words in bn:", latin_bn.most_common(15))
print("latin words in ja:", latin_ja.most_common(15))

# --- length / ratio per source ---
print("\nper-source:")
for src, grp in collections.defaultdict(list, {s: [x for x in items if x["source_file"] == s] for s in {x["source_file"] for x in items}}).items():
    bl = [len(x["bn"]) for x in grp]; jl = [len(x["ja"]) for x in grp]
    ra = [len(x["ja"]) / max(len(x["bn"]), 1) for x in grp]
    print(f"  {src}: n={len(grp)} bn_med={statistics.median(bl):.0f} ja_med={statistics.median(jl):.0f} ratio [{min(ra):.2f}-{max(ra):.2f}]")
ratios = sorted(items, key=lambda x: len(x["ja"]) / max(len(x["bn"]), 1))
print("ratio lowest 8:", [(x["id"], round(len(x["ja"])/len(x["bn"]), 2), x["source_file"][:12]) for x in ratios[:8]])
print("ratio highest 8:", [(x["id"], round(len(x["ja"])/len(x["bn"]), 2), x["source_file"][:12]) for x in ratios[-8:]])

# --- sentence alignment ---
def bn_sents(s): return s.count("।") + s.count("?") + s.count("!") + s.count("?") + s.count("！")
mismatch = [x for x in items if x["bn"].count("।") != x["ja"].count("。")]
print(f"\nsentence-count mismatch: {len(mismatch)}/{len(items)}")
print("  by source:", dict(collections.Counter(x["source_file"] for x in mismatch)))
print("  sample ids:", [x["id"] for x in mismatch[:15]])
no_final_bn = [x["id"] for x in items if not x["bn"].rstrip().endswith(("।", "?", "!", "?", "।", "”", "।"))]
# simpler: last char
no_final_bn = [x["id"] for x in items if x["bn"].rstrip() and x["bn"].rstrip()[-1] not in "।?!?！？"]
no_final_ja = [x["id"] for x in items if x["ja"].rstrip() and x["ja"].rstrip()[-1] not in "。？！"]
print("bn not ending with danda/?/!:", no_final_bn[:20], "count", len(no_final_bn))
print("ja not ending with 。/？/！:", no_final_ja[:20], "count", len(no_final_ja))

# --- quotes/brackets balance ---
unbal = []
for x in items:
    for a, b in [("「", "」"), ("『", "』"), ("“", "”"), ("(", ")"), ("（", "）")]:
        if x["ja"].count(a) != x["ja"].count(b) or x["bn"].count(a) != x["bn"].count(b):
            unbal.append(x["id"]); break
print("unbalanced quotes/brackets:", unbal[:30], "count", len(unbal))

# --- numbers (digit glyphs only) ---
BN_DIG = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
def bn_nums(s):
    return [int(t.translate(BN_DIG)) for t in re.findall(r"[0-9০-৯]+", s)]
def ja_nums(s):
    return [int(t) for t in re.findall(r"[0-9]+", s)]
num_mismatch = []
for x in items:
    b, j = bn_nums(x["bn"]), ja_nums(x["ja"])
    if sorted(b) != sorted(j):
        num_mismatch.append((x["id"], b, j, x["source_file"]))
print(f"\ndigit-number mismatch items: {len(num_mismatch)}")
for t in num_mismatch[:20]:
    print("  ", t)

# --- register ---
polite = sum(1 for x in items if "です。" in x["ja"] or "ます。" in x["ja"])
casual = [x["id"] for x in items if re.search(r"(よ|ね)。", x["ja"])]
print(f"\npolite-ending items: {polite}/{len(items)} | items with よ。/ね。: {len(casual)} sample={casual[:15]}")

# --- manual sample dump (seeded): 3 per source + 2 per category ---
random.seed(42)
sample_ids = set()
by_src = collections.defaultdict(list)
for x in items: by_src[x["source_file"]].append(x)
for grp in by_src.values():
    for x in random.sample(grp, min(3, len(grp))): sample_ids.add(x["id"])
by_cat = collections.defaultdict(list)
for x in items: by_cat[x["category"]].append(x)
for grp in by_cat.values():
    for x in random.sample(grp, min(2, len(grp))): sample_ids.add(x["id"])
# plus flagged: number mismatches + extreme ratios + first 12 sentence mismatches
for t in num_mismatch: sample_ids.add(t[0])
for x in ratios[:4] + ratios[-4:]: sample_ids.add(x["id"])
for x in mismatch[:12]: sample_ids.add(x["id"])
print(f"\nMANUAL SAMPLE ({len(sample_ids)} items):")
for i in sorted(sample_ids):
    x = by_id[i]
    print(f"\nid={i} [{x['category']}] src={x['source_file']} sid={x['source_id']}\n BN: {x['bn']}\n JA: {x['ja']}")
