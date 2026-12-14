"""Verify the Wikinews-compilation review list against actual ALT files.

Searches every quoted erroneous substring in:
  raw bn/ja text files, interim ja_ALT.jsonl, opus_cjk_clean/ja_ALT.jsonl
and prints hit counts + context for semantic items.
"""

import json
import re
from pathlib import Path

RAW_BN = Path("data/raw/opus_cjk/ja-bn/ALT/ALT.bn-ja.bn").read_text(encoding="utf-8").splitlines()
RAW_JA = Path("data/raw/opus_cjk/ja-bn/ALT/ALT.bn-ja.ja").read_text(encoding="utf-8").splitlines()
INT = [json.loads(l) for l in open("data/interim/opus_cjk/ja_ALT.jsonl", encoding="utf-8")]
CLEAN = [json.loads(l) for l in open("data/interim/opus_cjk_clean/ja_ALT.jsonl", encoding="utf-8")]
print("raw bn lines:", len(RAW_BN), "| raw ja lines:", len(RAW_JA), "| interim:", len(INT), "| clean:", len(CLEAN))
print("interim keys:", INT[0].keys() if INT else None)
print("sample interim:", json.dumps(INT[0], ensure_ascii=False)[:300] if INT else None)

def count_text(lines, sub):
    return sum(1 for l in lines if sub in l)

def count_jsonl(rows, field, sub):
    return sum(1 for r in rows if sub in str(r.get(field, "")))

def report(label, sub, kind):
    if kind == "bn":
        print(f"{label}: raw_bn={count_text(RAW_BN, sub)} int_tgt={count_jsonl(INT,'target',sub)} clean_tgt={count_jsonl(CLEAN,'target',sub)}  [{sub[:60]}]")
    else:
        print(f"{label}: raw_ja={count_text(RAW_JA, sub)} int_src={count_jsonl(INT,'source',sub)} clean_src={count_jsonl(CLEAN,'source',sub)}  [{sub[:60]}]")

BN_TYPO = [
 "আন্তরীক্ষ ও সামুদ্রিক নজরদারি আছে", "উপকুলবর্তী নিরাপত্তার", "ব্যাবধানে", "প্যলেস্তাইনের",
 "নির্ধারণে করতে সাহায্য", "অগ্রগতির সম্ভাবনা", "বার্ষিক্ক অর্থনৈতিক", "মৃত্যবরণকারী",
 "বুহুমূত্ররোগ", "স্টিভেন মোঞ্জে্যা", "বায়ুমণ্ডলে্র উপরে", "এনভায়রনমেন্টার হাইজিন",
 "শুল্ক ও আবগারি বিভাগ(C&FD)", "আগুণ লেগে যাওয়ার", "মনে করে হচ্ছে না", "কা্লৌন্ড্রার",
 "ফলস্বরুপ", "পরিমানে", "বাজা্রের বিকাশ", "ঘটনাস্থlলে", "পারমাণবিক শক্তি নির্গমের প্রধান",
 "সলিডা্রিটির", "সমালচনা", "গৃহীয় উদ্যোগের", "গোষ্ঠী্কে", "সদস্যেরামূল নিরাপত্তা",
 "বিদ্যায়লের কর্মকর্তারা", "সেন্টর ডান", "রুখে দিতে পারে দেওয়ার সম্ভাবনা", "আর্ডেন খাঁড়ি",
 "নটিক্যাল মেইল", "কিলোমিটা্র", "সমস্ত পন্য", "য়ামেরিকান সশস্ত্র বাহিনীর", "গসার্চ ইঞ্জিন",
 "কৃত্রিম উপহগ্রহ", "ওপরাধমূলক উপাদানগুলিকে", "ফিলাডেলফিয়া্তে", "হামাসত নামক",
 "বিলুপ্ত হপ্যে যাবে", "পূর্বাভাষে", "সর্বাধীক", "প্রকাঠামো", "সামগ্রী্র",
 "স্প্রে'র বদলে বদলে ব্রাশ দিয়ে", "বা্সটিকে", "ডেপুরিরা", "সরকার দবারা অনুমদিত",
 "কানিক পূর্বে", "চিথিপত্র", "ক্যাপ্টেন য়ই", "উইকলিলেস থেকে সরানো হোক",
 "সাবেক অ্যাাংকারিজ মেয়র", "পানিয় জল আর আর পাওয়া যায় না", "স্কটিশ ও সাউদার্ন এরার্জি",
 "ভেসে বেড়িয়ে আসছে", "মার্বেল এর আর্থিক সাফল্যের", "আমি খুব আনব্দিত যে",
 "বের হয়ে আসেন করে", "৩০ শতাংশেরএর মধ্যে", "উমুক্ত করা শুরু করবে",
 "২৪৫ মিনিয়ন পাউন্ড", "২০০৩ এর ফ্রেব্রুয়ারিতে", "যাব্বজীবন", "মুস্তাভেনী", "বক্রৃতাটিকে বলা হয়",
]
JA_TYPO = [
 "?龍斌", "Timi?郡", "チャールズ・ウッド?セントジェイムズ?アッシニボイア",
 "PearsonDrivingAssessments", "JoanaDudushi", "LenoxIndustrialTools301", "ShafqatMalik",
 "VoiceofAmerica", "MacOSX", "11月24日の〆切", "台湾クオリファイヤ−",
]

print("\n--- BN typo presence ---")
for s in BN_TYPO:
    report("bn", s, "bn")
print("\n--- JA typo presence ---")
for s in JA_TYPO:
    report("ja", s, "ja")

print("\n--- semantic contexts (interim records containing keyword) ---")
def ctx(label, kw, field="target", n=3):
    hits = [r for r in INT if kw in str(r.get(field, ""))]
    print(f"\n[{label}] kw={kw} field={field} hits={len(hits)}")
    for r in hits[:n]:
        print(f"  SRC: {str(r.get('source'))[:170]}")
        print(f"  TGT: {str(r.get('target'))[:170]}")

ctx("rugby-score", "৩১-৫")
ctx("masi", "মেসি চার মিনিট")
ctx("bortolussi-ja", "ボルトルッシ", "source")
ctx("hamlin-ja", "ハミルトンと互角", "source")
ctx("kyle-bn", "কেলি বুশ")
ctx("vtd-bn", "৯২% শতাংশের")
ctx("vtd-ja", "温暖な地域", "source")
ctx("ronpaul-bn", "১৯৯৮-এর লিবারটেরিয়ান")
ctx("falkirk-bn", "কিলমার্নক-কে হারাতে না পেরে")
ctx("falkirk-ja", "キルマーノックをホームで下すことができず", "source")
ctx("tres-bn", "কিউবিক মিটারে মাত্র 0.2 গ্রাম")
ctx("tres-ja", "立法cm", "source")
ctx("pge-bn", "বাণিজ্যিক বিমানের সহায়তায় বিস্ফোরণ")
ctx("graff-bn", "৬৯ অগাস্ট")
ctx("chamunda-bn", "নয়না দেবী মন্দিরে")
ctx("popov-bn", "এক-পঞ্চমাংশ কমানোর")
ctx("popov-ja", "2012年までに", "source")
ctx("medgames-bn", "টিই ছিল সোনার")
ctx("medgames-ja", "57個は金メダル", "source")
ctx("qantas-bn", "সাইরাইয়ের জন্য ফেরত")
ctx("mitch-bn", "মিচ বেন আই")
ctx("dell-bn", "ডেল কম্পিউটারের প্রতিষ্ঠাতা ও চেয়ারম্যান")
ctx("dell-ja", "マイケル・デル", "source")

print("\n--- duplicates ---")
for label, lines, sub in [
    ("bn kingsway dup", RAW_BN, "এডমন্টন থেকে হলেও ১৯৯১ সাল থেকে ভ্যাঙ্কুভারের শহরতলিতে থাকেন"),
    ("bn falkirk dup", RAW_BN, "২০০৫ সালের পরে এই প্রথম ফালকার্ক স্কটিশ ফুটবলের দ্বিতীয় স্তরে"),
    ("ja falkirk dup", RAW_JA, "2005年以来初めてとなる"),
    ("ja jurong dup", RAW_JA, "STOMPへの定期的寄稿者マイク・マク氏は"),
]:
    hits = [i + 1 for i, l in enumerate(lines) if sub in l]
    print(f"{label}: raw hits at lines {hits}")

print("\n--- formatting counts (interim target bn) ---")
pats = {
    "digit comma space digit": r"[০-৯],\s[০-৯]",
    "latin digit in bn": r"[0-9]",
    "danda no space": r"।[^\s।.!?]",
    "no space before (": r"[অ-হড়ঢ়য়]\(",
}
for name, pat in pats.items():
    c = sum(1 for r in INT if re.search(pat, str(r.get("target", ""))))
    print(f"{name}: records={c}/{len(INT)}")
