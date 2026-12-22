#!/usr/bin/env python3
"""Prepare a deduplicated CJK (ja/zh/ko -> bn) very_good pool for the 100k SFT run."""
import json, pathlib, random, unicodedata, collections
ROOT = pathlib.Path("/home/joy/projects/onucom")
SEED = 42
random.seed(SEED)

def norm(s): return unicodedata.normalize("NFC", str(s)).strip()

def load_jsonl(p):
    out=[]
    if not p.exists(): return out
    for line in p.open(encoding="utf-8"):
        if line.strip(): out.append(json.loads(line))
    return out

def load_json(p):
    if not p.exists(): return []
    d=json.load(open(p,encoding="utf-8"))
    return d if isinstance(d,list) else []

# --- ja-bn very_good sources ---
ja_rows=[]
# verified
for f in ["data/unified/verified/ja-bn/by_quality/very_good/ja_bn.jsonl",
          "data/unified/curated/ja-bn/by_quality/very_good/curated_ja_bn.jsonl",
          "data/unified/curated/ja-bn/incoming/arena_claude/by_quality/very_good/arena_claude_bn_ja.jsonl",
          "data/unified/synthetic/ja-bn/by_quality/very_good/synthetic_ja_bn.jsonl"]:
    for r in load_jsonl(ROOT/f):
        if r.get("quality")=="very_good" or "very_good" in str(f):
            ja_rows.append(r)
# arena accepted (filter very_good)
for r in load_jsonl(ROOT/"data/unified/curated/ja-bn/incoming/arena_claude/reviewed/arena_accepted_very_good_medium.jsonl"):
    if r.get("quality")=="very_good":
        ja_rows.append(r)

# --- zh-bn ---
zh_rows=load_jsonl(ROOT/"data/unified/verified/zh-bn/by_quality/very_good/zh_bn.jsonl")

# --- ko-bn ---
ko_rows=[]
for f in ["data/unified/verified/ko-bn/by_quality/very_good/ko_bn.jsonl",
          "data/unified/verified/ko-bn/by_quality/very_good/ko_bn_100001_110000.jsonl"]:
    ko_rows += load_jsonl(ROOT/f)
ko_rows += load_json(ROOT/"data/good quality/anukom_ko_bn_100001_110000_good.json")

def to_pair(r, lang):
    src = r.get("source") or r.get("ja") or r.get("ko") or r.get("zh")
    tgt = r.get("target") or r.get("bn")
    return {"src_lang": lang, "tgt_lang": "bn", "source": norm(src), "target": norm(tgt),
            "quality": "very_good", "provenance": r.get("provenance","verified")}

def dedup(rows):
    seen=set(); out=[]
    for r in rows:
        k=(r["source"], r["target"])
        if k in seen: continue
        seen.add(k); out.append(r)
    return out

ja_pairs=dedup([to_pair(r,"ja") for r in ja_rows])
zh_pairs=dedup([to_pair(r,"zh") for r in zh_rows])
ko_pairs=dedup([to_pair(r,"ko") for r in ko_rows])

print("ja unique", len(ja_pairs), "zh unique", len(zh_pairs), "ko unique", len(ko_pairs))

# sample targets
N_JA, N_ZH, N_KO = 25000, 15000, 10000
assert len(ja_pairs)>=N_JA and len(zh_pairs)>=N_ZH and len(ko_pairs)>=N_KO, "not enough"

ja_s = random.sample(ja_pairs, N_JA)
zh_s = random.sample(zh_pairs, N_ZH)
ko_s = random.sample(ko_pairs, N_KO)
cjk = ja_s + zh_s + ko_s
random.shuffle(cjk)

out = ROOT/"data/sft_cjk_50k.jsonl"
with out.open("w", encoding="utf-8", newline="\n") as f:
    for r in cjk:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("wrote", len(cjk), "to", out)

# save counts
summary = {"ja": len(ja_s), "zh": len(zh_s), "ko": len(ko_s), "total": len(cjk),
           "ja_pool": len(ja_pairs), "zh_pool": len(zh_pairs), "ko_pool": len(ko_pairs)}
(ROOT/"reports/sft_cjk_50k_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False))