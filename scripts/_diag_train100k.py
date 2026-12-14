import collections, json, re, statistics
from pathlib import Path

rows = [json.loads(l) for l in open("kaggle/data/train_100k.jsonl", encoding="utf-8") if l.strip()]
print("rows:", len(rows))
print("langs:", dict(collections.Counter(r.get("src_lang") for r in rows)))
print("keys sample:", rows[0].keys())
for lang in ("en", "zh", "ja", "ko"):
    rs = [r for r in rows if r.get("src_lang") == lang]
    if not rs: continue
    sl = [len(r["source"]) for r in rs]; tl = [len(r["target"]) for r in rs]
    bn_ok = sum(1 for r in rs if any(0x0980 <= ord(c) <= 0x09FF for c in r["target"])) / len(rs)
    ratio_out = sum(1 for r in rs if not (0.3 <= len(r["target"])/max(len(r["source"]),1) <= 3.0)) / len(rs)
    print(f"{lang}: n={len(rs)} src_chars med={statistics.median(sl):.0f} p90={sorted(sl)[int(len(sl)*0.9)]} max={max(sl)} | tgt med={statistics.median(tl):.0f} p90={sorted(tl)[int(len(tl)*0.9)]} max={max(tl)} | bn_script_rows={bn_ok:.2f} ratio_outside_0.3-3={ratio_out:.2f}")

# provenance/license fields if present
for k in ("provenance", "license", "source"):
    vals = collections.Counter(str(r.get(k)) for r in rows[:2000])
    if len(vals) > 1 or list(vals)[0] != "None":
        print(k, vals.most_common(8))

print("\nrandom-ish samples (every 20000th):")
for r in rows[::20000][:5]:
    print(f" [{r.get('src_lang')}] SRC: {r['source'][:80]!r}\n   TGT: {r['target'][:80]!r} prov={r.get('provenance')}")

# v2 log loss/lr lines (raw grep)
txt = Path("kaggle/output-mt5-v2/anukom-train-v2.log").read_text(encoding="utf-8", errors="ignore")
print("\n--- v2 log loss mentions:", txt.count("loss"))
for m in re.finditer(r".{0,40}loss.{0,80}", txt):
    print(m.group(0)[:140])
    break
lines = [l for l in txt.splitlines() if "loss" in l.lower()][:8]
for l in lines: print(l[:200])
