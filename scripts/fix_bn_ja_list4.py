"""Apply verified fixes from the fourth (current-file) review list.

Claim 27 (reverse the previous round's 何十万 fix) is rejected: BN
「লক্ষ লক্ষ মানুষ」 literally supports 何十万もの人々; the two reviewers
conflict and the current form is defensible. Claim 226 is rejected as
subjective (current possessive matches BN মানুষের কথা). All other claims
verified against current text and applied below.
"""

import collections
import json
import re
from pathlib import Path

PATH = Path("data/good quality/bn_ja_all_by_category.json")

FIXES = [
    (418, "ja", "対話や学び、心身の休息", "対話や創造性、心身の休息"),
    (1056, "ja", "何十万人もいます", "十万人もいます"),
    (1084, "ja", "目覚めるのを待っているのは、たった一つの小さな手がかりです。", "ほんの小さな手がかりひとつで、眠っていた記憶は目覚めます。"),
    (1158, "ja", "川に両岸があるからこそ", "川の両岸に堤防があるからこそ"),
    (188, "ja", "イントロを聴いただけで", "メロディーを聴いただけで"),
    (1067, "ja", "数年前の日記を読み返して、当時の自分の真剣さに思わず笑ってしまいました。", "数年前の日記を読み返して、自分が書いた文章に思わず笑ってしまいました。"),
    (1104, "ja", "特別な力や大きな余裕が必要なわけではありません", "莫大な富や特別な力が必要なわけではありません"),
    (1180, "ja", "千の灯りが灯り、一つひとつが小さな希望です", "千の灯がともり、一つひとつが小さな希望です"),
]


def main() -> None:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    items = [x for v in doc["categories"].values() for x in v]
    by_id = {x["id"]: x for x in items}
    assert len(items) == 1182
    before = {x["id"]: dict(x) for x in items}

    for fid, field, old, new in FIXES:
        rec = by_id[fid]
        n = rec[field].count(old)
        assert n == 1, f"id={fid} {field}: {old!r} occurs {n}x"
        rec[field] = rec[field].replace(old, new)

    PATH.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

    doc2 = json.loads(PATH.read_text(encoding="utf-8"))
    items2 = [x for v in doc2["categories"].values() for x in v]
    assert len(items2) == 1182
    assert [x["id"] for x in items2] == list(range(1, 1183))
    changed = sorted(i for i in before if items2[i - 1] != before[i])
    print("changed ids:", changed)
    assert changed == sorted({f[0] for f in FIXES})
    for fid, field, old, new in FIXES:
        assert old not in by_id[fid][field] and new in by_id[fid][field], (fid, old)

    def in_range(s, lo, hi):
        return [c for c in s if lo <= ord(c) <= hi]
    bn_bad = [x["id"] for x in items2 if in_range(x["bn"], 0xAC00, 0xD7A3) or in_range(x["bn"], 0x0600, 0x06FF) or in_range(x["bn"], 0x4E00, 0x9FFF)]
    ja_bad = [x["id"] for x in items2 if in_range(x["ja"], 0xAC00, 0xD7A3) or in_range(x["ja"], 0x0600, 0x06FF) or in_range(x["ja"], 0x0980, 0x09FF)]
    bn_latin = [(x["id"], re.findall(r"[A-Za-z]{2,}", x["bn"])) for x in items2 if re.findall(r"[A-Za-z]{2,}", x["bn"])]
    ja_latin = collections.Counter(w for x in items2 for w in re.findall(r"[A-Za-z]{2,}", x["ja"]))
    print("foreign bn/ja:", bn_bad, ja_bad, "| bn latin:", bn_latin, "| ja latin:", dict(ja_latin))
    assert not bn_bad and not ja_bad and not bn_latin and set(ja_latin) <= {"DNA", "LED", "GPS", "AI", "POP"}
    print("OK")


if __name__ == "__main__":
    main()
