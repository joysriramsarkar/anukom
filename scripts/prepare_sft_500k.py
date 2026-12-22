#!/usr/bin/env python3
"""Prepare a larger (500k) very_good SFT dataset: all CJK very_good + sampled en-bn very_good."""
import json, pathlib, random, unicodedata, collections
ROOT = pathlib.Path("/home/joy/projects/onucom")
SEED = 7
random.seed(SEED)

def norm(s):
    """Unicode NFC followed by recomposing Bengali nukta letters (U+09DC/DD/DF).

    Python's unicodedata.normalize('NFC', ...) decomposes U+09DC/DD/DF because
    they are in the Unicode Composition Exclusion table.
    """
    t = unicodedata.normalize("NFC", str(s)).strip()
    return (
        t.replace("\u09a1\u09bc", "\u09dc")  # ড + ় -> ড়
         .replace("\u09a2\u09bc", "\u09dd")  # ঢ + ় -> ঢ়
         .replace("\u09af\u09bc", "\u09df")  # য + ় -> য়
    )

# Load en-bn very_good from unified verified (streaming, collect up to 410k)
en_pool = []
seen = set()
en_file = ROOT/"data/unified/verified/en-bn/by_quality/very_good/en_bn.jsonl"
print("loading en-bn very_good...", flush=True)
with en_file.open(encoding="utf-8") as f:
    for line in f:
        if not line.strip(): continue
        r = json.loads(line)
        key = (norm(r["source"]), norm(r["target"]))
        if key in seen: continue
        seen.add(key)
        en_pool.append({"src_lang": "en", "tgt_lang": "bn", "source": key[0], "target": key[1],
                        "quality": "very_good", "provenance": r.get("provenance","en_bn_decisions")})
print("en unique pool:", len(en_pool), flush=True)

# CJK pool (reuse prepared 50k file + add more from sources for full ~90k)
cjk_pool = []
cjk_seen = set()
def add_cjk(rows, lang):
    global cjk_pool
    for r in rows:
        src = r.get("source") or r.get("ja") or r.get("ko") or r.get("zh")
        tgt = r.get("target") or r.get("bn")
        if not src or not tgt: continue
        key = (norm(src), norm(tgt))
        if key in cjk_seen: continue
        cjk_seen.add(key)
        cjk_pool.append({"src_lang": lang, "tgt_lang": "bn", "source": norm(src), "target": norm(tgt),
                         "quality": "very_good", "provenance": r.get("provenance","verified")})

# ja sources
for f in ["data/unified/verified/ja-bn/by_quality/very_good/ja_bn.jsonl",
          "data/unified/curated/ja-bn/by_quality/very_good/curated_ja_bn.jsonl",
          "data/unified/curated/ja-bn/incoming/arena_claude/by_quality/very_good/arena_claude_bn_ja.jsonl",
          "data/unified/synthetic/ja-bn/by_quality/very_good/synthetic_ja_bn.jsonl"]:
    for r in (json.loads(l) for l in (ROOT/f).open(encoding="utf-8") if l.strip()):
        if r.get("quality")=="very_good" or "very_good" in f:
            add_cjk([r], "ja")
for r in (json.loads(l) for l in (ROOT/"data/unified/curated/ja-bn/incoming/arena_claude/reviewed/arena_accepted_very_good_medium.jsonl").open(encoding="utf-8") if l.strip()):
    if r.get("quality")=="very_good":
        add_cjk([r], "ja")

# zh
for r in (json.loads(l) for l in (ROOT/"data/unified/verified/zh-bn/by_quality/very_good/zh_bn.jsonl").open(encoding="utf-8") if l.strip()):
    add_cjk([r], "zh")

# ko
for f in ["data/unified/verified/ko-bn/by_quality/very_good/ko_bn.jsonl",
          "data/unified/verified/ko-bn/by_quality/very_good/ko_bn_100001_110000.jsonl"]:
    for r in (json.loads(l) for l in (ROOT/f).open(encoding="utf-8") if l.strip()):
        add_cjk([r], "ko")
for r in json.load(open(ROOT/"data/good quality/anukom_ko_bn_100001_110000_good.json",encoding='utf-8')):
    add_cjk([r], "ko")

print("CJK unique pool:", len(cjk_pool), flush=True)
from collections import Counter
print("CJK by lang:", dict(Counter(r['src_lang'] for r in cjk_pool)), flush=True)

# Sample: use all CJK + sample en to reach 500k
N_CJK = len(cjk_pool)
N_EN = 500000 - N_CJK
print("sampling en:", N_EN, flush=True)
en_sample = random.sample(en_pool, N_EN)
final = en_sample + cjk_pool
random.shuffle(final)

out = ROOT/"data/sft_500k_v1.jsonl"
with out.open("w", encoding="utf-8", newline="\n") as f:
    for r in final:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("wrote", len(final), "to", out, flush=True)

summary = {"total": len(final), "by_src_lang": dict(Counter(r['src_lang'] for r in final)),
           "en_pool": len(en_pool), "en_sampled": N_EN, "cjk_pool": N_CJK,
           "cjk_by_lang": dict(Counter(r['src_lang'] for r in cjk_pool))}
(ROOT/"reports/sft_500k_v1_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False, indent=2))