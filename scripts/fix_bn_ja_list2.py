"""Apply the verified-still-present fixes from the second review list.

Every claim in the list was checked against the current file first.
Already-fixed claims (163, 323, 327, 788, 1161, 48, 580, 709, 1178, 787,
563, 326, formatting spaces, the reorder group 41/55/115/848/1172/1177,
50, 36, 331) and rejected claims (400 grammatical as-is, 23 wrong species
in the suggestion, 375 correct intransitive) are NOT touched here.
Each fix asserts its old substring occurs exactly once in that field;
the file is written only after all fixes succeed.
"""

import json
import re
from collections import Counter
from pathlib import Path

PATH = Path("data/good quality/bn_ja_all_by_category.json")

FIXES = [
    # Section 1: remaining confirmed errors
    (1124, "ja", "枝を低く垂れます", "枝を低く垂らします"),
    (148, "ja", "いざというときの電話はまずその番号にかかります", "いざというときはまずその番号に電話します"),
    (139, "ja", "お妃様", "王妃"),
    (52, "ja", "永遠にないものだからこそ", "永遠ではないものだからこそ"),
    (819, "ja", "一億人", "一千万人"),
    (27, "ja", "何百万もの人々", "何十万もの人々"),
    (372, "ja", "ナツメヤシの黒糖", "ナツメヤシのジャガリー"),
    (211, "bn", "মা বকার বদলে", "মা বকুনির বদলে"),
    (1158, "bn", "মা-র হাতে", "মায়ের হাতে"),
    # Section 2: semantic shifts still present
    (39, "ja", "今日私たちが木陰で休んでいる木は、自分の代では実をつけない木かもしれません。", "今日私たちが木陰で休んでいるその木の実は、私たちには食べられないかもしれません。"),
    (182, "ja", "よい答案が書けます", "うまく書けます"),
    (5, "ja", "窓の外では木の葉だけが", "窓の外ではニームの木の葉だけが"),
    (6, "ja", "額の汗", "汗"),
    (1064, "ja", "角の大きな木が", "角のバンヤンの木が"),
    # Section 3: fluency / consistency still present
    (44, "ja", "毎朝は真っ白な紙のようなもので、好きなことをいくらでも書けます。", "毎朝、真っ白な一枚の紙が広げられます。好きなことをいくらでも書けます。"),
    (377, "ja", "窓に下がると", "窓辺に吊るされると"),
    (76, "ja", "ミルク粥を作り始めました", "ライスプディングを作り始めました"),
    (957, "ja", "六点打が飛び出し", "シックスが飛び出し"),
    (262, "ja", "大太鼓の音", "ベンガルの太鼓ダクの音"),
    (276, "ja", "夕べの賛歌が", "夕べのキールタンが"),
    (22, "ja", "カシュの穂", "ススキ（カシュ）の穂"),
    (22, "ja", "お祭りの季節", "ドゥルガー・プージャーの季節"),
    (919, "ja", "刺し子布を作りました", "カンタ（刺し子の綿入れ布）を作りました"),
    (246, "ja", "バティヤリは", "バーティヤーリは"),
    (352, "ja", "タンブーラは", "タンプーラは"),
]


def main() -> None:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    items = [x for v in doc["categories"].values() for x in v]
    by_id = {x["id"]: x for x in items}
    before = {x["id"]: dict(x) for x in items}

    for fid, field, old, new in FIXES:
        rec = by_id[fid]
        n = rec[field].count(old)
        assert n == 1, f"id={fid} {field}: {old!r} occurs {n}x"
        rec[field] = rec[field].replace(old, new)

    PATH.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- verification ----
    doc2 = json.loads(PATH.read_text(encoding="utf-8"))
    items2 = [x for v in doc2["categories"].values() for x in v]
    assert len(items2) == 1183
    assert [x["id"] for x in items2] == list(range(1, 1184))
    changed = sorted(i for i in before if items2[i - 1] != before[i])
    expected = sorted({f[0] for f in FIXES})
    print(f"fixes applied: {len(FIXES)} substrings on {len(changed)} records")
    print("changed ids:", changed)
    assert changed == expected, (set(changed) ^ set(expected))

    for fid, field, old, new in FIXES:
        rec = by_id[fid]
        assert old not in rec[field] and new in rec[field], (fid, field, old, new)

    def in_range(s, lo, hi):
        return [c for c in s if lo <= ord(c) <= hi]
    bn_bad = [x["id"] for x in items2 if in_range(x["bn"], 0xAC00, 0xD7A3) or in_range(x["bn"], 0x0600, 0x06FF) or in_range(x["bn"], 0x4E00, 0x9FFF)]
    ja_bad = [x["id"] for x in items2 if in_range(x["ja"], 0xAC00, 0xD7A3) or in_range(x["ja"], 0x0600, 0x06FF) or in_range(x["ja"], 0x0980, 0x09FF)]
    print("bn foreign-script:", bn_bad, "| ja foreign-script:", ja_bad)
    assert not bn_bad and not ja_bad

    bn_latin = [(x["id"], re.findall(r"[A-Za-z]{2,}", x["bn"])) for x in items2 if re.findall(r"[A-Za-z]{2,}", x["bn"])]
    ja_latin = Counter(w for x in items2 for w in re.findall(r"[A-Za-z]{2,}", x["ja"]))
    print("bn latin:", bn_latin, "| ja latin:", dict(ja_latin))
    assert not bn_latin and set(ja_latin) <= {"DNA", "LED", "GPS", "AI", "POP"}
    print("OK")


if __name__ == "__main__":
    main()
