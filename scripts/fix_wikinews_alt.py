"""Apply verified Wikinews/ALT corrections to the WORKING interim files.

Targets: data/interim/opus_cjk/ja_ALT.jsonl and opus_cjk_clean/ja_ALT.jsonl.
Raw OPUS downloads in data/raw/ are deliberately NOT modified (provenance).

Each sentence fix logs present/absent (absent = already filtered out of the
working files during cleaning). Global typo/formatting fixes replace all
occurrences in the bn target (or ja source) field and report counts.
"""

import json
import re
from pathlib import Path

BN = "target"
JA = "source"

SENTENCE_FIXES = [
    # (field, old, new, label)
    (BN, "৩১-৫ গোলে হারিয়েছে", "৩১-৫ পয়েন্টে হারিয়েছে", "rugby score unit"),
    (BN, "অ্যান্ড্রিয়া মেসি চার মিনিটের মাথায় ট্রাইব্রেকারের মাধ্যমে ইটালির পক্ষে একটি গোল স্কোর করেন।",
          "অ্যান্ড্রিয়া মাজি শুরুর চার মিনিটের মাথায় একটি ট্রাই করে ইটালির হয়ে প্রথম পয়েন্ট তোলেন।", "masi try"),
    (BN, "কেলি বুশ তৃতীয় স্থান ধরে রেখেছেন", "কাইল বুশ তৃতীয় স্থান ধরে রেখেছেন", "kyle busch"),
    (BN, "৯২% শতাংশের দেহে", "৯২ শতাংশের দেহে", "vitamin D bn %"),
    (BN, "১৯৯৮-এর লিবারটেরিয়ান", "১৯৮৮-এর লিবারটেরিয়ান", "ron paul year (logged)"),
    (BN, "একটি বাণিজ্যিক বিমানের সহায়তায় বিস্ফোরণ এবং তদপরবর্তী আগুন নেভানো সম্ভব হয়।",
          "বিস্ফোরণ এবং পরবর্তী অগ্নিকাণ্ডকে প্রথমে একটি বাণিজ্যিক বিমান দুর্ঘটনা বলে মনে করা হয়েছিল।", "pge bn"),
    (BN, "৬৯ অগাস্ট সশস্ত্র ডাকাতের দল", "৬ আগস্ট সশস্ত্র ডাকাতের দল", "graff date"),
    (BN, "৫৩টিই ছিল সোনার", "৫৭টিই ছিল সোনার", "med games bn gold (EN=57)"),
    (BN, "মিচ বেন আই বলেন অ্যাম প্রাউড অফ বিবিসি লাইসেন্স ফী-পরিচালিত কর্পোরেশনের বিরুদ্ধে তার বাণিজ্যিক প্রতিদ্বন্দ্বী এবং ডান-পন্থী প্রেসের সময় বলেন।",
          "মিচ বেন \"আই অ্যাম প্রাউড অফ দ্য বিবিসি\" গানটি লিখেছেন, যা লাইসেন্স ফি-পরিচালিত কর্পোরেশনের বিরুদ্ধে তার বাণিজ্যিক প্রতিদ্বন্দ্বী ও ডানপন্থী প্রেসের সমালোচনার জবাবে।", "mitch ben bn"),
    (BN, "প্রতিপক্ষের মাঠে কিলমার্নক-কে হারাতে না পেরে", "ঘরের মাঠে কিলমার্নক-কে হারাতে না পেরে", "falkirk home (ja source wins)"),
    (BN, "সরবরাহের প্রাচুর্য সীমাবদ্ধতার কারণে", "সরবরাহ-সংক্রান্ত সীমাবদ্ধতার কারণে", "supply constraints term"),
    (BN, "ড্যাশবোর্ড লাইটের প্যারাডাইস গানটি", "\"প্যারাডাইস বাই দ্য ড্যাশবোর্ড লাইট\" গানটি", "paradise song title"),
    (BN, "যুক্তরাজ্যের টেইনে নিউকাসলে", "যুক্তরাজ্যের নিউক্যাসল আপন টাইনে", "newcastle name"),
    (BN, "প্রদাহজনিত পেটের অসুখ রোগের সাথে", "প্রদাহজনিত পেটের রোগের সাথে", "inflammatory disease phrase"),
    (JA, "ペナルティキックで3点を入れ", "ペナルティゴールを3本決めて", "bortolussi ja"),
    (JA, "デニー・ハミルトンと互角になった", "デニー・ハムリンと互角になった", "hamlin ja"),
    (JA, "特に温暖な地域と", "特に温帯地域と", "vitamin D ja temperate"),
    (JA, "1立法cmあたり0.2グラム", "1立方cmあたり0.2グラム", "tres ja kanji"),
    (JA, "I'mProudoftheBBC", "I'm Proud of the BBC", "mitch ja spaces"),
]

BN_GLOBALS = [
    ("উপকুলবর্তী", "উপকূলবর্তী"), ("রুপায়নের", "রূপায়ণের"),
    ("ব্যাবধানে", "ব্যবধানে"), ("প্যলেস্তাইনের", "প্যালেস্তাইনের"),
    ("নির্ধারণে করতে সাহায্য", "নির্ধারণ করতে সাহায্য"), ("মৃত্যবরণকারী", "মৃত্যুবরণকারী"),
    ("শুল্ক ও আবগারি বিভাগ(C&FD)", "শুল্ক ও আবগারি বিভাগ (C&ED)"),
    ("মনে করে হচ্ছে না", "মনে করা হচ্ছে না"), ("কা্লৌন্ড্রার", "ক্যালৌন্ড্রার"),
    ("ফলস্বরুপ", "ফলস্বরূপ"), ("পরিমানে", "পরিমাণে"), ("বাজা্রের বিকাশ", "বাজারের বিকাশ"),
    ("ঘটনাস্থlলে", "ঘটনাস্থলে"), ("পারমাণবিক শক্তি নির্গমের প্রধান", "পারমাণবিক শক্তি সংস্থার প্রধান"),
    ("সলিডা্রিটির", "সলিডারিটির"), ("সমালচনা", "সমালোচনা"), ("গোষ্ঠী্কে", "গোষ্ঠীকে"),
    ("বা্সটিকে", "বাসটিকে"), ("ডেপুরিরা", "ডেপুটিরা"), ("সরকার দবারা অনুমদিত", "সরকার দ্বারা অনুমোদিত"),
    ("কানিক পূর্বে", "খানিক পূর্বে"), ("চিথিপত্র", "চিঠিপত্র"),
    ("উইকলিলেস থেকে সরানো হোক", "উইকিলিকস থেকে সরানো হোক"),
    ("মার্বেল এর আর্থিক সাফল্যের", "মার্ভেলের আর্থিক সাফল্যের"),
    ("মার্কেল সুপারহিরো", "মার্ভেল সুপারহিরো"),
    ("আমি খুব আনব্দিত যে", "আমি খুব আনন্দিত যে"), ("উমুক্ত করা শুরু করবে", "উন্মুক্ত করা শুরু করবে"),
    ("যাব্বজীবন", "যাবজ্জীবন"), ("মুস্তাভেনী", "মুসেভেনি"),
    ("বায়ুমণ্ডলে্র উপরে", "বায়ুমণ্ডলের উপরে"),
    ("এনভায়রনমেন্টার হাইজিন ডিপার্টমেন্টের", "এনভায়রনমেন্টাল হাইজিন ডিপার্টমেন্টের"),
    ("আর্ডেন খাঁড়ি অঞ্চলে", "এডেন উপসাগর অঞ্চলে"), ("নটিক্যাল মেইল", "নটিক্যাল মাইল"),
    ("কিলোমিটা্র", "কিলোমিটার"), ("সমস্ত পন্য", "সমস্ত পণ্য"), ("গসার্চ ইঞ্জিন", "সার্চ ইঞ্জিন"),
    ("কৃত্রিম উপহগ্রহ", "কৃত্রিম উপগ্রহ"), ("ওপরাধমূলক উপাদানগুলিকে", "অপরাধমূলক উপাদানগুলিকে"),
    ("হামাসত নামক", "হামাস নামক"), ("পূর্বাভাষে", "পূর্বাভাসে"), ("সর্বাধীক", "সর্বাধিক"),
    ("প্রকাঠামো", "পরিকাঠামো"), ("সামগ্রী্র", "সামগ্রীর"),
    # section 2(kha) spelling unification (order matters: longer first)
    ("হিশেবে", "হিসেবে"), ("হিশেব", "হিসাব"), ("জিনিশপত্র", "জিনিসপত্র"), ("জিনিশ", "জিনিস"),
    ("সরকারী", "সরকারি"), ("ইংরাজি", "ইংরেজি"), ("আফগানিস্থান", "আফগানিস্তান"),
    ("প্রধান মন্ত্রী", "প্রধানমন্ত্রী"), ("মন্ত্রীসভা", "মন্ত্রিসভা"), ("তৈরী", "তৈরি"),
    ("জারী", "জারি"), ("গীর্জা", "গির্জা"), ("সুনামী", "সুনামি"), ("পরিসেবা", "পরিষেবা"),
    ("সনাক্ত", "শনাক্ত"), ("কারনে", "কারণে"), ("গ্রহন", "গ্রহণ"), ("ধারনা", "ধারণা"),
    ("প্রার্থণা", "প্রার্থনা"), ("জনগন", "জনগণ"), ("মি:", "মি."), ("রেপ:", "রেপ."), ("ডা:", "ডা."),
]

JA_GLOBALS = [
    ("?龍斌", "郝龍斌"), ("Timi?郡", "ティミシュ郡（Timiș郡）"),
    ("PearsonDrivingAssessments", "Pearson Driving Assessments"),
    ("JoanaDudushi", "Joana Dudushi"), ("ShafqatMalik", "Shafqat Malik"),
    ("VoiceofAmerica", "Voice of America"), ("MacOSX", "Mac OS X"),
    ("台湾クオリファイヤ−", "台湾クオリファイヤー"),
]

BN_DIG = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def fix_bn(dst_field, text):
    orig = text
    # conditional semantic: TrES-4 cubic metre -> cubic centimetre
    if "TrES-4" in text:
        text = text.replace("কিউবিক মিটারে", "ঘনসেন্টিমিটারে")
    # conditional semantic: Chamunda/Naina Devi record UP -> North India
    if "নয়না দেবী" in text or "নয়না দেবী" in text:
        text = text.replace("উত্তর প্রদেশে", "উত্তর ভারতে")
    for old, new in BN_GLOBALS:
        text = text.replace(old, new)
    # formatting
    prev = None
    while prev != text:
        prev = text
        text = re.sub(r"([০-৯]),\s+([০-৯])", r"\1,\2", text)
    lat = text.translate(BN_DIG) if dst_field == BN else text
    text = lat
    prev = None
    while prev != text:
        prev = text
        text = re.sub(r"(।)([অ-হড়ঢ়য়])", r"\1 \2", text)
    text = re.sub(r"([অ-হড়ঢ়য়])\(", r"\1 \(", text)
    return text


def process(path):
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    n0 = len(rows)
    print(f"\n== {path} rows={n0}")
    for field, old, new, label in SENTENCE_FIXES:
        hits = [r for r in rows if old in str(r.get(field, ""))]
        if hits:
            for r in hits:
                r[field] = r[field].replace(old, new)
            print(f"  APPLIED {label}: {len(hits)} rec")
        else:
            print(f"  absent  {label}")
    # popov log-only (unverifiable year in interim presence check)
    pop = [r for r in rows if "পপভ" in r.get(BN, "")]
    print(f"  popov records in file: {len(pop)} (no change; year unverified)")
    changed_globals = {}
    for r in rows:
        before_t = r[BN]
        r[BN] = fix_bn(BN, r[BN])
        if r[BN] != before_t:
            changed_globals[r.get("id")] = True
    for r in rows:
        for old, new in JA_GLOBALS:
            if old in r[JA]:
                r[JA] = r[JA].replace(old, new)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"  rows unchanged: {len(rows) == n0}; bn global/format changed records: {len(changed_globals)}")
    return rows


def verify(path, rows):
    bad_bn = ["ব্যাবধানে", "ফলস্বরুপ", "পরিমানে", "ঘটনাস্থlলে", "সমালচনা", "সরকারী", "হিশেব", "জিনিশ", "ইংরাজি", "আফগানিস্থান", "৩১-৫ গোলে", "৯২% শতাংশের", "প্রতিপক্ষের মাঠে কিলমার্নক"]
    bad_ja = ["?龍斌", "Timi?郡", "PearsonDrivingAssessments", "MacOSX", "I'mProudoftheBBC", "温暖な地域"]
    tb = {s: sum(1 for r in rows if s in r[BN]) for s in bad_bn}
    tj = {s: sum(1 for r in rows if s in r[JA]) for s in bad_ja}
    print(" remaining bad bn:", {k: v for k, v in tb.items() if v}, "| ja:", {k: v for k, v in tj.items() if v})
    lat = sum(1 for r in rows if re.search(r"[0-9]", r[BN]))
    comma = sum(1 for r in rows if re.search(r"[০-৯],\s[০-৯]", r[BN]))
    danda = sum(1 for r in rows if re.search(r"।[অ-হড়ঢ়য়]", r[BN]))
    print(f" latin-digit bn records={lat} comma-space records={comma} danda-nospace records={danda}")


for p in ["data/interim/opus_cjk/ja_ALT.jsonl", "data/interim/opus_cjk_clean/ja_ALT.jsonl"]:
    rows = process(p)
    verify(p, rows)
print("done")
