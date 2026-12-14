import collections
import json
import re
from pathlib import Path

RAW_BN = Path("data/raw/opus_cjk/ja-bn/ALT/ALT.bn-ja.bn").read_text(encoding="utf-8").splitlines()
RAW_JA = Path("data/raw/opus_cjk/ja-bn/ALT/ALT.bn-ja.ja").read_text(encoding="utf-8").splitlines()
INT = [json.loads(l) for l in open("data/interim/opus_cjk/ja_ALT.jsonl", encoding="utf-8")]
CLEAN = [json.loads(l) for l in open("data/interim/opus_cjk_clean/ja_ALT.jsonl", encoding="utf-8")]

def raw_hits(lines, sub):
    return [i + 1 for i, l in enumerate(lines) if sub in l]

def show_raw(label, bn_kw=None, ja_kw=None):
    print(f"\n[{label}]")
    for i in (raw_hits(RAW_BN, bn_kw) if bn_kw else [])[:2]:
        print(f" BN line {i}: {RAW_BN[i-1][:170]}")
        print(f" JA line {i}: {RAW_JA[i-1][:170]}")
    for i in (raw_hits(RAW_JA, ja_kw) if ja_kw else [])[:2]:
        print(f" JA line {i}: {RAW_JA[i-1][:170]}")
        print(f" BN line {i}: {RAW_BN[i-1][:170]}")

show_raw("masi", bn_kw="মেসি", ja_kw="マージ")
show_raw("bortolussi", ja_kw="ボルトルッシ")
show_raw("hamlin", ja_kw="ハミルトン", bn_kw="কেলি বুশ")
show_raw("ronpaul", bn_kw="রন পল")
show_raw("tres", bn_kw="0.2 গ্রাম", ja_kw="立法")
show_raw("pge", bn_kw="বাণিজ্যিক বিমান")
show_raw("graff", bn_kw="অগাস্ট সশস্ত্র ডাকাত")
show_raw("chamunda", bn_kw="নয়না দেবী")
show_raw("popov", bn_kw="পপভ", ja_kw="ポポフ")
show_raw("medgames", bn_kw="সোনার", ja_kw="57個は金メダル")
show_raw("qantas", bn_kw="সাইরাই")
show_raw("dell", bn_kw="ডেল কম্পিউটারের প্রতিষ্ঠাতা", ja_kw="マイケル・デル")
show_raw("variant-agro", bn_kw="অগ্রগত")
show_raw("variant-agun", bn_kw="আগু")

print("\n--- mitch ben full interim record ---")
for r in INT:
    if "মিচ বেন" in r["target"]:
        print("SRC:", r["source"]); print("TGT:", r["target"]); break

print("\n--- section2(kha) global bn spellings in interim target (counts) ---")
pairs = [
    ("সরকারী", "সরকারি"), ("বেসরকারী", "বেসরকারি"), ("হিশেবে", "হিসেবে"), ("হিশেব", "হিসাব"),
    ("জিনিশপত্র", "জিনিসপত্র"), ("জিনিশ", "জিনিস"), ("ইংরাজি", "ইংরেজি"), ("আফগানিস্থান", "আফগানিস্তান"),
    ("প্রধান মন্ত্রী", "প্রধানমন্ত্রী"), ("মন্ত্রীসভা", "মন্ত্রিসভা"), ("তৈরী", "তৈরি"),
    ("জারী", "জারি"), ("গীর্জা", "গির্জা"), ("সুনামী", "সুনামি"), ("পরিসেবা", "পরিষেবা"),
    ("সনাক্ত", "শনাক্ত"), ("কারনে", "কারণে"), ("গ্রহন", "গ্রহণ"), ("ধারনা", "ধারণা"),
    ("প্রার্থণা", "প্রার্থনা"), ("জনগন", "জনগণ"), ("মি:", "মি."), ("রেপ:", "রেপ."), ("ডা:", "ডা."),
]
for old, new in pairs:
    ci = sum(r["target"].count(old) for r in INT)
    cc = sum(r["target"].count(old) for r in CLEAN)
    if ci or cc:
        print(f"  {old} -> {new}: interim occ={ci} clean occ={cc}")

print("\n--- section2(ka) bn terminology presence (interim target) ---")
for kw in ["লোকসভায় জমা দেওয়া হয়েছে", "পাকিস্তানি অন্তর্দেশীয় মন্ত্রী", "চলন্ত অস্ট্রেলিয় বজরা",
           "সরবরাহের প্রাচুর্য সীমাবদ্ধতার", "ড্যাশবোর্ড লাইটের প্যারাডাইস", "যুক্তরাজ্যের টেইনে নিউকাসলে",
           "২ জন বৈজ্ঞানিক", "প্রদাহজনিত পেটের অসুখ রোগের সাথে"]:
    hits = [r for r in INT if kw in r["target"]]
    print(f"  {kw}: interim={len(hits)}")
    for r in hits[:1]:
        print(f"    SRC: {r['source'][:150]}\n    TGT: {r['target'][:170]}")

print("\n--- duplicates in interim (target/source counts) ---")
for label, field, sub in [
    ("kingsway bn", "target", "এডমন্টন থেকে হলেও ১৯৯১ সাল থেকে ভ্যাঙ্কুভারের শহরতলিতে থাকেন"),
    ("falkirk bn", "target", "২০০৫ সালের পরে এই প্রথম ফালকার্ক স্কটিশ ফুটবলের দ্বিতীয় স্তরে"),
    ("falkirk ja", "source", "2005年以来初めてとなる"),
    ("jurong ja", "source", "STOMPへの定期的寄稿者マイク・マク氏は"),
]:
    ci = sum(1 for r in INT if sub in r[field]); cc = sum(1 for r in CLEAN if sub in r[field])
    print(f"  {label}: interim={ci} clean={cc}")

print("\n--- formatting in RAW bn (for comparison) ---")
raw_bn_text = "\n".join(RAW_BN)
for name, pat in [("digit comma space digit", r"[০-৯],\s[০-৯]"), ("latin digit", r"[0-9]"), ("danda no space", r"।[^\s।.!?]"), ("no space before (", r"[অ-হড়ঢ়য়]\(")]:
    print(f"  {name}: raw_bn matches={len(re.findall(pat, raw_bn_text))} interim_records={sum(1 for r in INT if re.search(pat, r['target']))}")
