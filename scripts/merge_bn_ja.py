"""Merge ALL curated BN-JA paragraph pairs in data/good quality/ into one file.

Output: data/good quality/bn_ja_all_by_category.json
  - items grouped under unified categories (25)
  - every record keeps source_category / source_file / source_id
  - exact (bn, ja) duplicate pairs are kept once (first occurrence wins);
    a byte-identical duplicate source file therefore contributes 0 records
  - a truncated source file (invalid JSON) contributes its complete objects,
    salvaged with an incremental JSON decoder; the broken tail item is dropped

Category harmonisation: coarse labels use an explicit map, "prefix: topic"
labels use the prefix, and per-item topic titles use keyword rules over the
label's words (original label is always preserved, so mapping is reversible).
"""

import collections
import json
import re
from pathlib import Path

BASE = Path("data/good quality")
OUT_NAME = "bn_ja_all_by_category.json"

# ingestion priority (first occurrence wins on exact-pair dedupe)
FILE_ORDER = [
    "jp-bn.json",
    "bn_ja_pairs_300_399.json",
    "bn_ja_pairs_500_700.json",
    "bn_ja_pairs_701_1000.json",
    "Qwen_json_20261214_s74srm531.json",
    "Qwen_json_20261214_r85xd80xl.json",
    "Qwen_json_20261214_qqpcpdhfj.json",
    "Qwen_json_20261214_r7rj4lptz.json",
    "Qwen_json_20261214_tdbc3ewao.json",
]

CATEGORY_ORDER = [
    "প্রকৃতি, ঋতু ও সকাল",
    "দৈনন্দিন জীবন ও ঘরোয়া মুহূর্ত",
    "খাদ্য, চা ও রান্নাঘর",
    "পরিবার, বন্ধুত্ব ও সম্পর্ক",
    "শিক্ষা, জ্ঞান ও আত্মউন্নয়ন",
    "সাহিত্য, শিল্প ও সংগীত",
    "গান ও সংগীত",
    "সংস্কৃতি ও উৎসব",
    "কর্মজীবন, অধ্যবসায় ও স্বপ্ন",
    "বিজ্ঞান ও প্রযুক্তি",
    "সংখ্যা, গণিত ও হিসাব",
    "সংবাদ ও গণমাধ্যম",
    "স্বাস্থ্য ও সুস্থতা",
    "চিকিৎসা ও জরুরি পরিস্থিতি",
    "কেনাকাটা ও পরিষেবা",
    "কথোপকথন ও অনুভূতি",
    "পরিবেশ",
    "ইতিহাস ও ঐতিহ্য",
    "খেলাধুলা",
    "প্রাণীজগৎ",
    "অর্থ ও সমাজজীবন",
    "ভ্রমণ, পথ ও শহর",
    "স্মৃতি, সময় ও শৈশব",
    "সমাজ, মানবতা ও ন্যায়বিচার",
    "জীবনদর্শন, সহমর্মিতা ও আশা",
]

EXACT_MAP = {
    # jp-bn.json + bn_ja_pairs_300_399.json
    "দৈনন্দিন জীবন": "দৈনন্দিন জীবন ও ঘরোয়া মুহূর্ত",
    "প্রকৃতি ও ঋতু": "প্রকৃতি, ঋতু ও সকাল",
    "পরিবার ও সম্পর্ক": "পরিবার, বন্ধুত্ব ও সম্পর্ক",
    "শিক্ষা ও শেখা": "শিক্ষা, জ্ঞান ও আত্মউন্নয়ন",
    "কর্মজীবন": "কর্মজীবন, অধ্যবসায় ও স্বপ্ন",
    "বিজ্ঞান ও প্রযুক্তি": "বিজ্ঞান ও প্রযুক্তি",
    "স্বাস্থ্য ও সুস্থতা": "স্বাস্থ্য ও সুস্থতা",
    "ভ্রমণ": "ভ্রমণ, পথ ও শহর",
    "সংস্কৃতি ও উৎসব": "সংস্কৃতি ও উৎসব",
    "জীবনদর্শন ও অনুপ্রেরণা": "জীবনদর্শন, সহমর্মিতা ও আশা",
    "সকাল, প্রকৃতি ও ঋতু": "প্রকৃতি, ঋতু ও সকাল",
    "দৈনন্দিন জীবন ও ঘরোয়া মুহূর্ত": "দৈনন্দিন জীবন ও ঘরোয়া মুহূর্ত",
    "খাদ্য, চা ও রান্নাঘরের গল্প": "খাদ্য, চা ও রান্নাঘর",
    "ভ্রমণ, পথ ও শহর": "ভ্রমণ, পথ ও শহর",
    "বই, ভাষা ও শিল্পকলা": "সাহিত্য, শিল্প ও সংগীত",
    "বন্ধুত্ব, পরিবার ও মানবিক সম্পর্ক": "পরিবার, বন্ধুত্ব ও সম্পর্ক",
    "কাজ, অধ্যবসায় ও স্বপ্ন": "কর্মজীবন, অধ্যবসায় ও স্বপ্ন",
    "স্মৃতি, সময় ও নীরবতা": "স্মৃতি, সময় ও শৈশব",
    "বিজ্ঞান, প্রযুক্তি ও আধুনিক যুগ": "বিজ্ঞান ও প্রযুক্তি",
    "জীবনদর্শন, সহমর্মিতা ও আশা": "জীবনদর্শন, সহমর্মিতা ও আশা",
    "প্রকৃতি, পরিবেশ ও ঋতু": "প্রকৃতি, ঋতু ও সকাল",
    "শিক্ষা, জ্ঞান ও আত্মউন্নয়ন": "শিক্ষা, জ্ঞান ও আত্মউন্নয়ন",
    "সময়, স্মৃতি ও শৈশব": "স্মৃতি, সময় ও শৈশব",
    "বন্ধুত্ব, পরিবার ও সম্পর্ক": "পরিবার, বন্ধুত্ব ও সম্পর্ক",
    "সমাজ, মানবতা ও ন্যায়বিচার": "সমাজ, মানবতা ও ন্যায়বিচার",
    "বিজ্ঞান, প্রযুক্তি ও ভবিষ্যৎ": "বিজ্ঞান ও প্রযুক্তি",
    "সাহিত্য, শিল্প ও সংস্কৃতি": "সাহিত্য, শিল্প ও সংগীত",
    "কর্মজীবন, অধ্যবসায় ও সৃজনশীলতা": "কর্মজীবন, অধ্যবসায় ও স্বপ্ন",
    "ভ্রমণ, ভূগোল ও আবিষ্কার": "ভ্রমণ, পথ ও শহর",
    # bn_ja_pairs_500_700.json
    "রান্না ও খাবার": "খাদ্য, চা ও রান্নাঘর",
    "কেনাকাটা ও পরিষেবা": "কেনাকাটা ও পরিষেবা",
    "চিকিৎসা ও জরুরি পরিস্থিতি": "চিকিৎসা ও জরুরি পরিস্থিতি",
    "কথোপকথন ও অনুভূতি": "কথোপকথন ও অনুভূতি",
    "পরিবেশ": "পরিবেশ",
    "ইতিহাস ও ঐতিহ্য": "ইতিহাস ও ঐতিহ্য",
    "খেলাধুলা": "খেলাধুলা",
    "শিল্প, সাহিত্য ও সংগীত": "সাহিত্য, শিল্প ও সংগীত",
    "প্রাণীজগৎ": "প্রাণীজগৎ",
    "অর্থ ও সমাজজীবন": "অর্থ ও সমাজজীবন",
    # bn_ja_pairs_701_1000.json
    "সংখ্যা ও হিসাব": "সংখ্যা, গণিত ও হিসাব",
    "বিজ্ঞান": "বিজ্ঞান ও প্রযুক্তি",
    "সংবাদ": "সংবাদ ও গণমাধ্যম",
    "গান ও সংগীত": "গান ও সংগীত",
}

PREFIX_MAP = {
    "সংখ্যা ও গণিত": "সংখ্যা, গণিত ও হিসাব",
    "বিজ্ঞান": "বিজ্ঞান ও প্রযুক্তি",
    "সংবাদ": "সংবাদ ও গণমাধ্যম",
    "গান": "গান ও সংগীত",
}

# keyword rules for per-item topic labels; matched on whole words of the
# label (split on spaces/hyphens), phrases matched as substrings.
RULES = [
    (("জীবনদর্শন",), "জীবনদর্শন, সহমর্মিতা ও আশা"),
    (("গণিত",), "সংখ্যা, গণিত ও হিসাব"),
    (("সংবাদ",), "সংবাদ ও গণমাধ্যম"),
    (("প্রযুক্তি", "কৃত্রিম", "সামাজিক মাধ্যম", "গোপনীয়তা", "মহাকাশ", "বিজ্ঞান"), "বিজ্ঞান ও প্রযুক্তি"),
    (("চা", "রান্না", "রান্নাঘর", "খাবার"), "খাদ্য, চা ও রান্নাঘর"),
    (("ঘুম", "বিশ্রাম", "স্বাস্থ্য", "ধ্যান", "মনোযোগ", "অসুস্থতা", "হাঁটা", "চিকিৎসা"), "স্বাস্থ্য ও সুস্থতা"),
    (("বই", "পাঠাগার", "পাঠাভ্যাস", "কবিতা", "হাইকু", "আলোকচিত্র", "সিনেমা", "হস্তশিল্প", "মৃৎশিল্প", "বুনন", "ইকেবানা", "শিল্প", "শিল্পী"), "সাহিত্য, শিল্প ও সংগীত"),
    (("গান", "সংগীত", "নৃত্য"), "গান ও সংগীত"),
    (("ভাষা শেখা", "অনুবাদ", "শিক্ষক", "পরীক্ষা", "শিক্ষা"), "শিক্ষা, জ্ঞান ও আত্মউন্নয়ন"),
    (("পাখি", "বিড়াল", "প্রাণী", "মাছ"), "প্রাণীজগৎ"),
    (("জল", "পরিবেশ", "পুনর্ব্যবহার", "দুর্যোগ"), "পরিবেশ"),
    (("ইতিহাস", "জাদুঘর", "স্থাপত্য"), "ইতিহাস ও ঐতিহ্য"),
    (("মার্শাল", "খেলা"), "খেলাধুলা"),
    (("টাকা",), "অর্থ ও সমাজজীবন"),
    (("ভ্রমণ", "ট্রেন", "ট্রেনযাত্রা", "রেলযাত্রা", "যাত্রা", "মানচিত্র", "হোমস্টে", "শহর", "গ্রাম"), "ভ্রমণ, পথ ও শহর"),
    (("পূজা", "ঈদ", "বড়দিন", "হোলি", "নববর্ষ"), "সংস্কৃতি ও উৎসব"),
    (("স্মৃতি", "শৈশব", "চিঠি", "অ্যালবাম", "সময়"), "স্মৃতি, সময় ও শৈশব"),
    (("প্রকৃতি", "বর্ষা", "পাহাড়", "পর্বত", "সমুদ্র", "নদী", "ভোর", "রাত", "রাতের", "সকাল", "বাগান", "গাছ", "বৃক্ষ", "ফুল", "মেঘ", "চাঁদ", "চন্দ্র", "শরৎ", "শীত", "ঋতু"), "প্রকৃতি, ঋতু ও সকাল"),
    (("পরিবার", "ঠাকুমা", "বন্ধুত্ব", "প্রতিবেশী", "অতিথি", "অতিথিপরায়ণতা", "বৃদ্ধ", "শ্রবণ", "ভালোবাসা"), "পরিবার, বন্ধুত্ব ও সম্পর্ক"),
    (("কাজ", "দলগত", "নেতৃত্ব", "ভুল স্বীকার"), "কর্মজীবন, অধ্যবসায় ও স্বপ্ন"),
    (("বাজার", "দৈনন্দিন"), "দৈনন্দিন জীবন ও ঘরোয়া মুহূর্ত"),
    (("স্বেচ্ছাসেবা", "বিশ্বমানবতা", "যুদ্ধ"), "সমাজ, মানবতা ও ন্যায়বিচার"),
]
FALLBACK = "জীবনদর্শন, সহমর্মিতা ও আশা"


def unify(cat: str) -> tuple[str, str]:
    """Return (unified_category, how) where how in {exact, prefix, rule, fallback}."""
    if cat in EXACT_MAP:
        return EXACT_MAP[cat], "exact"
    if ":" in cat:
        pre = cat.split(":", 1)[0].strip()
        if pre in PREFIX_MAP:
            return PREFIX_MAP[pre], "prefix"
    words = set(re.split(r"[\s\-]+", cat.replace(" ও ", " ")))
    for tokens, unified in RULES:
        for t in tokens:
            if (" " in t and t in cat) or t in words:
                return unified, "rule"
    return FALLBACK, "fallback"


def load_file(path: Path) -> tuple[list[dict], bool]:
    """Load items; on parse failure salvage complete objects. Returns (items, salvaged)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        data = json.loads(text)
        return (data["items"] if isinstance(data, dict) else data), False
    except json.JSONDecodeError:
        pass
    items, i, dec = [], 0, json.JSONDecoder()
    while True:
        j = text.find("{", i)
        if j < 0:
            break
        try:
            obj, end = dec.raw_decode(text[j:])
        except json.JSONDecodeError:
            i = j + 1
            continue
        if isinstance(obj, dict) and "bn" in obj and "ja" in obj:
            items.append(obj)
        i = j + end
    return items, True


def main() -> None:
    present = {p.name for p in BASE.glob("*.json")} - {OUT_NAME}
    ordered = [n for n in FILE_ORDER if n in present]
    ordered += sorted(present - set(ordered))

    records, source_stats, fallback_labels = [], [], collections.Counter()
    seen_pairs = set()
    for idx, name in enumerate(ordered):
        items, salvaged = load_file(BASE / name)
        kept = deduped = 0
        for pos, x in enumerate(items):
            pair = (x["bn"], x["ja"])
            if pair in seen_pairs:
                deduped += 1
                continue
            seen_pairs.add(pair)
            unified, how = unify(x["category"])
            if how == "fallback":
                fallback_labels[x["category"]] += 1
            records.append({
                "category": unified,
                "bn": x["bn"], "ja": x["ja"],
                "source_category": x["category"],
                "source_file": name,
                "source_id": x.get("id"),
                "source_block": (1 if pos < 100 else 2) if name == "jp-bn.json" else None,
            })
            kept += 1
        source_stats.append({
            "file": name, "raw_items": len(items), "kept": kept,
            "deduped_exact_pairs": deduped, "salvaged_from_truncated_json": salvaged,
        })

    grouped = {c: [] for c in CATEGORY_ORDER}
    for r in records:
        grouped[r["category"]].append(r)

    items_by_cat, new_id = {}, 0
    for cat in CATEGORY_ORDER:
        out_items = []
        for r in grouped[cat]:
            new_id += 1
            out_items.append({"id": new_id, **r})
        items_by_cat[cat] = out_items

    doc = {
        "title": "বাংলা-জাপানি অনুচ্ছেদ জোড়া (একীভূত, ক্যাটাগরি অনুযায়ী)",
        "description": (
            "data/good quality/ ফোল্ডারের সব বাংলা-জাপানি জোড়া এক ফাইলে, "
            "একীভূত ক্যাটাগরি অনুযায়ী সাজানো। প্রতিটি রেকর্ডে মূল ক্যাটাগরি, "
            "উৎস ফাইল ও উৎস id সংরক্ষিত আছে। হুবহু একই (বাংলা, জাপানি) জোড়া "
            "একবারই রাখা হয়েছে। একটি বাংলা অনুচ্ছেদ দুটি ভিন্ন জাপানি অনুবাদসহ "
            "দুবার আছে (jp-bn.json-এ)। একটি উৎস ফাইল অসম্পূর্ণ (truncated) ছিল; "
            "তার সম্পূর্ণ অংশগুলো উদ্ধার করে নেওয়া হয়েছে।"
        ),
        "total": new_id,
        "unique_bn": len({r["bn"] for r in records}),
        "unique_ja": len({r["ja"] for r in records}),
        "sources": source_stats,
        "exact_category_map": EXACT_MAP,
        "prefix_category_map": PREFIX_MAP,
        "fallback_topic_labels": dict(sorted(fallback_labels.items())),
        "categories": items_by_cat,
    }

    out = BASE / OUT_NAME
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"wrote {out}  total={new_id}  unique_bn={doc['unique_bn']}  unique_ja={doc['unique_ja']}")
    for s in source_stats:
        flag = " [salvaged]" if s["salvaged_from_truncated_json"] else ""
        print(f"  src {s['file']}: raw={s['raw_items']} kept={s['kept']} deduped={s['deduped_exact_pairs']}{flag}")
    for cat in CATEGORY_ORDER:
        print(f"  {cat}: {len(items_by_cat[cat])}")
    print(f"  fallback topic labels: {len(fallback_labels)}")


if __name__ == "__main__":
    main()
