"""Apply verified fixes from the third review list to the merged BN-JA file.

Every claim was checked against the current text first. Already-fixed claims
(39, 27, 243/352, 563, 326 anthem name, formatting spaces, the reorder group)
and rejected claims (23/372 date-palm terminology, 32 wordplay, 97, 179, 264,
957, 1085) are not touched. Duplicate pair: old id 1109 (horizontal-line
version) is deleted, the 1110 (地平線) version is kept, then ids renumber.
"""

import collections
import json
import re
from pathlib import Path

PATH = Path("data/good quality/bn_ja_all_by_category.json")
DELETE_ID = 1109

FIXES = [
    # ---- group 1: confirmed errors still present ----
    (31, "ja", "誰のために急ぐこともなく", "誰のためにも急ぐことなく"),
    (45, "ja", "土砂も", "肥沃な泥（沖積土）も"),
    (46, "ja", "その認識こそが謙虚にしてくれます", "その認識こそが、私たちを謙虚にしてくれます"),
    (61, "bn", "জানালার কাঁচে", "জানালার কাচে"),
    (115, "bn", "সার্বজনীন", "সর্বজনীন"),
    (116, "ja", "母の魚のカレーの湯気", "母の魚のスープ煮（マチェル・ジョル）の湯気"),
    (260, "ja", "君ならわかるかもしれない。", "わかるかもしれません。"),
    (282, "ja", "聞いてみよう。", "聞いてみましょう。"),
    (294, "ja", "好きな歌手は誰？", "好きな歌手は誰ですか。"),
    (300, "ja", "明らかにしよう。", "明らかにしましょう。"),
    (321, "bn", "একাকীত্ব", "একাকিত্ব"),
    (321, "ja", "「おい、御者よ」", "「おお、牛車引きの兄さんよ」"),
    (326, "ja", "二つの国の国歌となったのです", "二つの国の歌声となったのです"),
    (354, "source_category", "গান: জুমুর ও দোতারা", "গান: ঝুমুর ও দোতারা"),
    (355, "bn", "একাকীত্বকে", "একাকিত্বকে"),
    (364, "ja", "誰かがそばにいて、どこかにいて、", "誰がそばにいて、どこにいて、"),
    (406, "ja", "一つずつ進めよう。", "一つずつ進めましょう。"),
    (808, "ja", "同じ出来事を二つの新聞を並べて読むと", "同じ出来事を報じる二つの新聞を並べて読むと"),
    (847, "ja", "自分自身にも笑いかけてあげてください", "自分自身も笑わせてあげてください"),
    (1003, "ja", "取り分けておこう。", "取り分けておきましょう。"),
    (1009, "ja", "どう返すか考えてね。", "どう返すか考えてくださいね。"),
    (1146, "bn", "একাকীত্ব এক জিনিস নয়। একাকীত্বে", "একাকিত্ব এক জিনিস নয়। একাকিত্বে"),
    # ---- group 3: fluency / consistency still present ----
    (1, "ja", "朝の最初の光が", "夜明けの最初の光が"),
    (1, "ja", "遠くの木立から", "遠くの木の枝から"),
    (1, "ja", "一日の疲れを受け止める力", "一日の疲れを癒やす力"),
    (3, "ja", "白いススキが風に吹かれて", "ススキ（カシュ）の白い穂が風に吹かれて"),
    (41, "ja", "すすきの白い波が", "ススキ（カシュ）の白い波が"),
    (5, "ja", "町全体が眠りについたようです", "町内全体が眠りについたようです"),
    (5, "ja", "ニームの木の葉だけが", "ニームの葉だけが"),
    (42, "ja", "私たちの信念も時にそう——見えなくても", "私たちの信念も時に同じで、見えなくても"),
    (43, "ja", "初雨が乾いた土の香りを立ちのぼらせ", "雨季の最初の雨が乾いた土の香りを立ちのぼらせ"),
    (44, "ja", "すべての扉が少し開いています", "すべての扉が半開きになっています"),
    (54, "ja", "一日を少し前に進め、", "一日を少し早く始め、"),
    (54, "ja", "あなたと自分の思いだけです", "あなたとあなたの思いだけです"),
    (83, "ja", "素朴な家庭料理の味は", "素朴な豆のスープ（ダール）とご飯の味は"),
    (91, "ja", "豆のスープに香辛料の油を加えると", "豆のスープ（ダール）に香辛料の油を加えると"),
    (113, "ja", "豆カレーとご飯を思い出す", "豆のスープ（ダール）とご飯を思い出す"),
    (88, "ja", "冷たいレモネードを一杯飲むと", "冷たい塩と砂糖入りのレモン水を一杯飲むと"),
    (154, "ja", "高齢者はゆっくり歩くので、自分の速度を落とすこと", "高齢者はゆっくり歩くので、一緒に歩くときに自分の歩調を落とすこと"),
    (276, "ja", "夕べのキールタンが盛り上がりました", "夕べのキールタン（賛歌）が盛り上がりました"),
    (337, "ja", "歌は時に、別れに耐える形を与えてくれます。", "歌は時に、別れを少し和らげてくれます。"),
    (519, "ja", "人の良心の必要は増えていきます", "人の良心がますます必要になっていきます"),
    (635, "ja", "今月15日までに", "次の15日までに"),
    (896, "ja", "申し訳ないけれど、", "申し訳ありませんが、"),
    (903, "ja", "これ、ほんの気持ちです。見た瞬間に、君のことを思い出しました。", "はい、これ、ほんの気持ちだよ。見た瞬間に、君のことを思い出した。"),
    (1178, "ja", "与えたものが返ってくる。", "与えたものがそのまま返ってきます。"),
]


def main() -> None:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    items = [x for v in doc["categories"].values() for x in v]
    by_id = {x["id"]: x for x in items}
    assert len(items) == 1183

    # safety on the duplicate to delete
    dup = by_id[DELETE_ID]
    assert "水平線" in dup["ja"] and dup["bn"] == by_id[1110]["bn"]

    for fid, field, old, new in FIXES:
        rec = by_id[fid]
        n = rec[field].count(old)
        assert n == 1, f"id={fid} {field}: {old!r} occurs {n}x"
        rec[field] = rec[field].replace(old, new)

    # expected pair multiset after fixes, before deletion
    expected = collections.Counter((x["bn"], x["ja"]) for x in items)
    deleted_pair = (dup["bn"], dup["ja"])
    expected[deleted_pair] -= 1
    if expected[deleted_pair] == 0:
        del expected[deleted_pair]

    # delete old id 1109 and renumber in existing category order
    new_categories = {}
    nid = 0
    for cat, cat_items in doc["categories"].items():
        out = []
        for x in cat_items:
            if x["id"] == DELETE_ID:
                continue
            nid += 1
            x = dict(x)
            x["id"] = nid
            out.append(x)
        new_categories[cat] = out
    doc["categories"] = new_categories
    doc["total"] = nid
    all_items = [x for v in new_categories.values() for x in v]
    doc["unique_bn"] = len({x["bn"] for x in all_items})
    doc["unique_ja"] = len({x["ja"] for x in all_items})
    for s in doc.get("sources", []):
        if s.get("file") == "jp-bn.json":
            s["kept"] -= 1

    PATH.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- verification ----
    doc2 = json.loads(PATH.read_text(encoding="utf-8"))
    items2 = [x for v in doc2["categories"].values() for x in v]
    assert len(items2) == 1182
    assert [x["id"] for x in items2] == list(range(1, 1183))
    got = collections.Counter((x["bn"], x["ja"]) for x in items2)
    assert got == expected, "pair multiset mismatch after fixes+deletion"
    assert all("水平線" not in x["ja"] for x in items2 if x["bn"].startswith("অন্ধকার যত গভীর"))
    kept = [x for x in items2 if x["bn"].startswith("অন্ধকার যত গভীর")]
    print(f"fixes applied: {len(FIXES)} substrings; deleted old id {DELETE_ID}; total now {len(items2)}")
    print("kept duplicate copy (new id):", [(x["id"], x["ja"][:30]) for x in kept])
    print("unique_bn:", doc2["unique_bn"], "| unique_ja:", doc2["unique_ja"])

    def in_range(s, lo, hi):
        return [c for c in s if lo <= ord(c) <= hi]
    bn_bad = [x["id"] for x in items2 if in_range(x["bn"], 0xAC00, 0xD7A3) or in_range(x["bn"], 0x0600, 0x06FF) or in_range(x["bn"], 0x4E00, 0x9FFF)]
    ja_bad = [x["id"] for x in items2 if in_range(x["ja"], 0xAC00, 0xD7A3) or in_range(x["ja"], 0x0600, 0x06FF) or in_range(x["ja"], 0x0980, 0x09FF)]
    print("bn foreign-script:", bn_bad, "| ja foreign-script:", ja_bad)
    assert not bn_bad and not ja_bad
    bn_latin = [(x["id"], re.findall(r"[A-Za-z]{2,}", x["bn"])) for x in items2 if re.findall(r"[A-Za-z]{2,}", x["bn"])]
    ja_latin = collections.Counter(w for x in items2 for w in re.findall(r"[A-Za-z]{2,}", x["ja"]))
    print("bn latin:", bn_latin, "| ja latin:", dict(ja_latin))
    assert not bn_latin and set(ja_latin) <= {"DNA", "LED", "GPS", "AI", "POP"}
    print("OK")


if __name__ == "__main__":
    main()
