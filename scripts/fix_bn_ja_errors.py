"""Fix the 10 verified defects in data/good quality/bn_ja_all_by_category.json.

Each fix targets one record id and one exact substring (asserted to occur
exactly once in that field), so no other pair is touched.
"""

import json
import re
from pathlib import Path

PATH = Path("data/good quality/bn_ja_all_by_category.json")

FIXES = [
    # id, field, old, new, note
    (576, "bn", "ওমুরা সাতোশি", "ওসুমি ইয়োশিনোরি", "autophagy Nobel 2016 = Ohsumi (JA already correct)"),
    (342, "bn", "অ unchanged", "অপরিবর্তিত", "English 'unchanged' in Bengali"),
    (548, "bn", "missing", "অনুপস্থিত", "English 'missing' in Bengali"),
    (699, "bn", "margins-এ", "প্রান্তে", "English 'margins' in Bengali"),
    (331, "ja", "buzzing", "ビリビリとした音", "English 'buzzing' in Japanese"),
    (351, "ja", "ターイー", "サターイー", "sthayi transliteration"),
    (351, "ja", "antara", "アンタラー", "romanised 'antara' in Japanese"),
    (361, "ja", "effortless に", "無理なく自然に", "English 'effortless' in Japanese"),
    (692, "ja", "pocket", "ポケット", "English 'pocket' in Japanese"),
    (663, "ja", "轨道", "軌道", "simplified Chinese glyph for Japanese 軌道"),
    (673, "ja", "曲った", "曲がった", "wrong okurigana"),
]


def main() -> None:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    items = [x for v in doc["categories"].values() for x in v]
    by_id = {x["id"]: x for x in items}
    before = {x["id"]: (x["bn"], x["ja"]) for x in items}

    for fid, field, old, new, note in FIXES:
        rec = by_id[fid]
        assert rec[field].count(old) == 1, f"id={fid} {field}: {old!r} occurs {rec[field].count(old)}x"
        rec[field] = rec[field].replace(old, new)
        print(f"fixed id={fid} [{field}] ({note})\n  - {old}\n  + {new}")

    PATH.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- verification ----
    doc2 = json.loads(PATH.read_text(encoding="utf-8"))
    items2 = [x for v in doc2["categories"].values() for x in v]
    assert len(items2) == 1183
    changed = sorted(i for i in before if (by_id[i]["bn"], by_id[i]["ja"]) != before[i])
    print("\nchanged ids:", changed)
    assert changed == sorted({f[0] for f in FIXES})

    bn_latin = [(x["id"], re.findall(r"[A-Za-z]{2,}", x["bn"])) for x in items2 if re.findall(r"[A-Za-z]{2,}", x["bn"])]
    ja_latin = collections = {}
    from collections import Counter
    ja_latin = Counter(w for x in items2 for w in re.findall(r"[A-Za-z]{2,}", x["ja"]))
    print("bn latin remaining:", bn_latin)
    print("ja latin remaining (legit acronyms only):", dict(ja_latin))
    assert not bn_latin
    assert set(ja_latin) <= {"DNA", "LED", "GPS", "AI", "POP"}
    joined_ja = " ".join(x["ja"] for x in items2)
    assert "轨道" not in joined_ja and "曲った" not in joined_ja
    assert "ওমুরা সাতোশি" not in by_id[576]["bn"] and "ওসুমি ইয়োশিনোরি" in by_id[576]["bn"]
    print("\nOK: fixes applied, no other pair changed, leakage clean")


if __name__ == "__main__":
    main()
