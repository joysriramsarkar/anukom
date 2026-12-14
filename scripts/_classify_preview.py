import collections
import json
from pathlib import Path

BASE = Path("data/good quality")

def load(p):
    d = json.loads(p.read_text(encoding="utf-8"))
    return d["items"] if isinstance(d, dict) else d

def salvage(p):
    raw = p.read_text(encoding="utf-8", errors="replace")
    out, i, dec = [], 0, json.JSONDecoder()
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
            out.append(obj)
        i = j + end
    return out

def unify(cat):
    if ":" in cat:
        pre = cat.split(":", 1)[0].strip()
        return {
            "সংখ্যা ও গণিত": "সংখ্যা, গণিত ও হিসাব",
            "বিজ্ঞান": "বিজ্ঞান ও প্রযুক্তি",
            "সংবাদ": "সংবাদ ও গণমাধ্যম",
            "গান": "গান ও সংগীত",
        }.get(pre, "UNMAPPED-PREFIX")
    rules = [
        (("জীবনদর্শন",), "জীবনদর্শন, সহমর্মিতা ও আশা"),
        (("গণিত",), "সংখ্যা, গণিত ও হিসাব"),
        (("সংবাদ",), "সংবাদ ও গণমাধ্যম"),
        (("প্রযুক্তি", "কৃত্রিম", "সামাজিক মাধ্যম", "গোপনীয়তা", "মহাকাশ", "বিজ্ঞান"), "বিজ্ঞান ও প্রযুক্তি"),
        (("চা", "রান্না", "খাবার"), "খাদ্য, চা ও রান্নাঘর"),
        (("ঘুম", "বিশ্রাম", "স্বাস্থ্য", "ধ্যান", "মনোযোগ", "অসুস্থতা", "হাঁটা"), "স্বাস্থ্য ও সুস্থতা"),
        (("বই", "পাঠাগার", "পাঠাভ্যাস", "কবিতা", "হাইকু", "আলোকচিত্র", "সিনেমা", "হস্তশিল্প", "মৃৎশিল্প", "বুনন", "ইকেবানা"), "সাহিত্য, শিল্প ও সংগীত"),
        (("গান", "সংগীত", "নৃত্য"), "গান ও সংগীত"),
        (("ভাষা শেখা", "অনুবাদ", "শিক্ষক", "পরীক্ষা", "শিক্ষা"), "শিক্ষা, জ্ঞান ও আত্মউন্নয়ন"),
        (("পাখি", "বিড়াল", "প্রাণী"), "প্রাণীজগৎ"),
        (("জল", "পরিবেশ", "পুনর্ব্যবহার", "দুর্যোগ"), "পরিবেশ"),
        (("ইতিহাস", "জাদুঘর", "স্থাপত্য"), "ইতিহাস ও ঐতিহ্য"),
        (("মার্শাল", "খেলা"), "খেলাধুলা"),
        (("টাকা",), "অর্থ ও সমাজজীবন"),
        (("ভ্রমণ", "ট্রেন", "মানচিত্র", "হোমস্টে", "শহর", "গ্রাম"), "ভ্রমণ, পথ ও শহর"),
        (("পূজা", "ঈদ", "বড়দিন", "হোলি", "নববর্ষ"), "সংস্কৃতি ও উৎসব"),
        (("স্মৃতি", "শৈশব", "চিঠি", "অ্যালবাম", "সময়"), "স্মৃতি, সময় ও শৈশব"),
        (("প্রকৃতি", "বর্ষা", "পাহাড়", "সমুদ্র", "নদী", "ভোর", "রাত", "বাগান", "গাছ", "ঋতু"), "প্রকৃতি, ঋতু ও সকাল"),
        (("পরিবার", "ঠাকুমা", "বন্ধুত্ব", "প্রতিবেশী", "অতিথি", "বৃদ্ধ", "শ্রবণ"), "পরিবার, বন্ধুত্ব ও সম্পর্ক"),
        (("কাজ", "দলগত", "নেতৃত্ব", "ভুল স্বীকার"), "কর্মজীবন, অধ্যবসায় ও স্বপ্ন"),
        (("বাজার", "দৈনন্দিন"), "দৈনন্দিন জীবন ও ঘরোয়া মুহূর্ত"),
        (("স্বেচ্ছাসেবা", "বিশ্বমানবতা"), "সমাজ, মানবতা ও ন্যায়বিচার"),
    ]
    for tokens, unified in rules:
        if any(t in cat for t in tokens):
            return unified
    return "জীবনদর্শন, সহমর্মিতা ও আশা (fallback)"

for name in ["Qwen_json_20261214_s74srm531.json", "Qwen_json_20261214_tdbc3ewao.json"]:
    p = BASE / name
    items = salvage(p) if "tdbc" in name else load(p)
    print(f"\n===== {name} n={len(items)} =====")
    seen = {}
    for x in items:
        seen.setdefault(x["category"], unify(x["category"]))
    for cat, uni in seen.items():
        print(f"  {cat!r} -> {uni}")
    if "tdbc" in name:
        bad = [x["id"] for x in items if not x["bn"].strip() or not x["ja"].strip()]
        print("  empty salvaged:", bad)
