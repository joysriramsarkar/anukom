import json
from pathlib import Path

doc = json.loads(Path("data/good quality/bn_ja_all_by_category.json").read_text(encoding="utf-8"))
items = [x for v in doc["categories"].values() for x in v]
by = {x["id"]: x for x in items}

# claimed runs: (merged_id_range, sid_range) from the list
RUNS = [
    (range(11, 21), range(11, 21)),
    (range(128, 138), range(41, 51)),
    (range(159, 169), range(21, 31)),
    (range(194, 204), range(71, 81)),
    (range(390, 400), range(81, 91)),
    (range(424, 434), range(61, 71)),
    (range(1033, 1042), range(91, 100)),
    (range(1070, 1080), range(31, 41)),
    (range(1087, 1097), range(51, 61)),
    (list(range(1109, 1119)) + [1119], list(range(1, 11)) + [100]),
]

BLOCK2_CAT = [
    (1, 10, "জীবনদর্শন, সহমর্মিতা ও আশা"),
    (11, 20, "প্রকৃতি, পরিবেশ ও ঋতু"),
    (21, 30, "শিক্ষা, জ্ঞান ও আত্মউন্নয়ন"),
    (31, 40, "সময়, স্মৃতি ও শৈশব"),
    (41, 50, "বন্ধুত্ব, পরিবার ও সম্পর্ক"),
    (51, 60, "সমাজ, মানবতা ও ন্যায়বিচার"),
    (61, 70, "বিজ্ঞান, প্রযুক্তি ও ভবিষ্যৎ"),
    (71, 80, "সাহিত্য, শিল্প ও সংস্কৃতি"),
    (81, 90, "কর্মজীবন, অধ্যবসায় ও সৃজনশীলতা"),
    (91, 99, "ভ্রমণ, ভূগোল ও আবিষ্কার"),
    (100, 100, "জীবনদর্শন, সহমর্মিতা ও আশা"),
]
def block2_cat(sid):
    for a, b, c in BLOCK2_CAT:
        if a <= sid <= b:
            return c
    return None

total = 0
bad = []
for id_range, sid_range in RUNS:
    for mid, sid in zip(id_range, sid_range):
        total += 1
        x = by[mid]
        ok = (x["source_file"] == "jp-bn.json" and x["source_block"] == 2
              and x["source_id"] == sid and x["source_category"] == block2_cat(sid))
        if not ok:
            bad.append((mid, sid, x["source_file"], x["source_block"], x["source_id"], x["source_category"]))
print(f"claimed ids checked: {total}")
print(f"records NOT matching (jp-bn, block2, claimed sid, block2 category): {len(bad)}")
for b in bad[:10]:
    print("  ", b)

# block1 jp-bn records for contrast
b1 = [x["id"] for x in items if x["source_file"] == "jp-bn.json" and x["source_block"] == 1]
b2 = [x["id"] for x in items if x["source_file"] == "jp-bn.json" and x["source_block"] == 2]
print(f"jp-bn block1 records: {len(b1)}, block2 records: {len(b2)}")
claimed = [i for r, _ in RUNS for i in r]
print("claimed ids == block2 jp-bn ids set?", set(claimed) == set(b2))

print("\n--- special ids ---")
for i in (399, 423, 433, 563):
    x = by[i]
    print(f"\nid={i} block={x['source_block']} sid={x['source_id']} srccat={x['source_category']} cat={x['category']}")
    print(f" BN: {x['bn']}")
    print(f" JA: {x['ja']}")
