import collections
import glob
import json
import re
import statistics
from pathlib import Path

def find_preds():
    for pat in ["kaggle/output-mt5-v2/**/predictions.jsonl", "kaggle/output/**/predictions.jsonl"]:
        hits = glob.glob(pat, recursive=True)
        if hits:
            return hits
    return []

print("prediction files:", find_preds())
print("metrics files:", glob.glob("kaggle/**/metrics.json", recursive=True))
print("log files:", glob.glob("kaggle/**/*.log", recursive=True)[:10])
print("train_100k local:", glob.glob("**/train_100k.jsonl", recursive=True)[:5])

def analyse(path, tag):
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    print(f"\n===== {tag}: {path} n={len(rows)} =====")
    by = collections.defaultdict(list)
    for r in rows: by[r.get("src_lang", "?")].append(r)
    for lang, rs in sorted(by.items()):
        preds = [r.get("pred", "") for r in rs]
        refs = [r.get("target", "") for r in rs]
        empty = sum(1 for p in preds if not p.strip())
        bn = sum(1 for p in preds for c in p if 0x0980 <= ord(c) <= 0x09FF)
        tot = sum(len(p) for p in preds) or 1
        pr = statistics.mean(len(p) for p in preds); rr = statistics.mean(len(t) for t in refs)
        templ = sum(1 for p in preds if p.startswith("তিনি বলেন") or p.startswith("তিনি"))
        print(f" {lang}: n={len(rs)} empty={empty} pred_chars={pr:.0f} ref_chars={rr:.0f} len_ratio={pr/max(rr,1):.2f} bn_script%={100*bn/tot:.0f} start-তিনি={templ}")
    for lang in ("en", "ja"):
        rs = by.get(lang, [])[:2]
        for r in rs:
            print(f" [{lang}] SRC: {r.get('source','')[:90]}")
            print(f"      PRED: {r.get('pred','')[:110]}")
            print(f"      REF : {r.get('target','')[:110]}")

for p in find_preds():
    analyse(p, p.split("/")[1] if "/" in p else p)

# loss lines from logs if present
for lp in glob.glob("kaggle/**/*.log", recursive=True):
    txt = Path(lp).read_text(encoding="utf-8", errors="ignore")
    losses = re.findall(r"'loss': ([0-9.]+).*?'learning_rate': ([0-9.e-]+)", txt)
    if losses:
        print(f"\nlog {lp}: {len(losses)} loss lines; first={losses[0]} mid={losses[len(losses)//2]} last={losses[-1]}")
