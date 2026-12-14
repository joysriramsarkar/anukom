"""Filter train_100k CJK pairs by whitened XLM-R alignment score.

Threshold 0.20 chosen from the audit calibration (FLORES known-good pairs
keep ~91-94% at this cutoff; shuffled pairs keep ~1-3%). Also requires
target word_count >= 3 (filter_cjk_quality convention). English rows are
kept untouched (manual audit: ~80% fully correct, short correct pairs are
penalised by the instrument). Outputs (gitignored data files):
  data/processed/train_100k_cjk_filtered.jsonl  (CJK only, filtered)
  data/processed/train_100k_clean.jsonl         (en as-is + filtered CJK)
Rows gain an `align_score` field (null for en in the clean mix).
"""

import collections
import json
import random
import statistics
import sys
from pathlib import Path

import torch
from transformers import AutoModel, AutoTokenizer

sys.path.insert(0, str(Path("src").resolve()))
from anukom.data.normalize import word_count  # noqa: E402

THR = 0.20
device = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained("xlm-roberta-large")
model = AutoModel.from_pretrained("xlm-roberta-large", dtype=torch.bfloat16 if device == "cuda" else torch.float32).to(device).eval()
print("device:", device, flush=True)


def embed(texts):
    out = []
    for i in range(0, len(texts), 48):
        enc = tok(texts[i:i + 48], return_tensors="pt", padding=True, truncation=True, max_length=192).to(device)
        with torch.inference_mode():
            h = model(**enc).last_hidden_state.float()
        mask = enc["attention_mask"].unsqueeze(-1)
        out.append(((h * mask).sum(1) / mask.sum(1).clamp(min=1)).cpu())
        if (i // 48) % 200 == 0:
            print(f"  embedded {i + len(texts[i:i+48])}/{len(texts)}", flush=True)
    return torch.cat(out)


def load_jsonl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


rows = load_jsonl("kaggle/data/train_100k.jsonl")
cjk = [r for r in rows if r.get("src_lang") in ("zh", "ja", "ko")]
en = [r for r in rows if r.get("src_lang") == "en"]
print("CJK rows:", len(cjk), "EN rows:", len(en))

# FLORES calibration pairs (known-good), same whitening pool
bn = {r.get("id", r.get("sentence_id")): r for r in load_jsonl("data/eval/flores/devtest/ben_Beng.jsonl")}
flores = {}
for lang, fn in [("zh", "cmn_Hans.jsonl"), ("ja", "jpn_Jpan.jsonl"), ("ko", "kor_Hang.jsonl")]:
    pairs = []
    for r in load_jsonl(f"data/eval/flores/devtest/{fn}")[:400]:
        k = r.get("id", r.get("sentence_id"))
        if k in bn:
            pairs.append((r["source"] if "source" in r else r.get("text", ""), bn[k].get("target", bn[k].get("text", ""))))
    flores[lang] = pairs

texts = []
for lang in ("zh", "ja", "ko"):
    texts += [a for a, _ in flores[lang]] + [b for _, b in flores[lang]]
texts += [r["source"] for r in cjk] + [r["target"] for r in cjk]
print("embedding", len(texts), "sentences...", flush=True)
emb = embed(texts)

mean = emb.mean(0, keepdim=True)
X = emb - mean
cov = X.T @ X / max(len(X) - 1, 1)
evals, evecs = torch.linalg.eigh(cov)
idx = torch.argsort(evals, descending=True)[:256]
Wm = evecs[:, idx] / torch.sqrt(evals[idx] + 1e-5).unsqueeze(0)
H = torch.nn.functional.normalize(X @ Wm, dim=-1)


def cos(a, b):
    return torch.nn.functional.cosine_similarity(a, b, dim=-1).tolist()


rng = random.Random(7)
pos = 0
for lang in ("zh", "ja", "ko"):
    n = len(flores[lang])
    fs, ft = H[pos:pos + n], H[pos + n:pos + 2 * n]
    pos += 2 * n
    good = cos(fs, ft)
    shuf = list(range(n)); rng.shuffle(shuf)
    bad = cos(fs, ft[shuf])
    print(f"{lang} FLORES-good keep@0.20: {sum(1 for v in good if v >= THR)/len(good):.3f} | shuffled keep@0.20: {sum(1 for v in bad if v >= THR)/len(bad):.3f}")

s_emb, t_emb = H[pos:pos + len(cjk)], H[pos + len(cjk):]
sims = cos(s_emb, t_emb)

kept = []
stats = {}
for lang in ("zh", "ja", "ko"):
    idxs = [i for i, r in enumerate(cjk) if r["src_lang"] == lang]
    lang_rows = []
    drop_sim = drop_wc = 0
    for i in idxs:
        r = dict(cjk[i])
        r["align_score"] = round(float(sims[i]), 4)
        if sims[i] < THR:
            drop_sim += 1
        elif word_count(r["target"]) < 3:
            drop_wc += 1
        else:
            lang_rows.append(r)
    stats[lang] = {"total": len(idxs), "kept": len(lang_rows), "drop_score": drop_sim, "drop_wc_only": drop_wc}
    kept += lang_rows
    print(lang, stats[lang])

Path("data/processed").mkdir(parents=True, exist_ok=True)
with open("data/processed/train_100k_cjk_filtered.jsonl", "w", encoding="utf-8") as f:
    for r in kept:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

en_rows = [{**r, "align_score": None} for r in en]
clean = en_rows + kept
rng.shuffle(clean)
with open("data/processed/train_100k_clean.jsonl", "w", encoding="utf-8") as f:
    for r in clean:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("CJK kept:", len(kept), "/", len(cjk), "| clean total:", len(clean))

# spot samples: lowest kept (borderline) per lang, for manual precision check
with open("reports/_filtered_borderline.txt", "w", encoding="utf-8") as f:
    for lang in ("zh", "ja", "ko"):
        rs = sorted([r for r in kept if r["src_lang"] == lang], key=lambda r: r["align_score"])[:8]
        f.write(f"\n===== {lang} LOWEST KEPT =====\n")
        for r in rs:
            f.write(f"\nsim={r['align_score']}\n SRC: {r['source'][:170]}\n TGT: {r['target'][:170]}\n")
print("done")
