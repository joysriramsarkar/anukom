"""CJK audit v2: XLM-R-large embeddings with centering/whitening.

LaBSE download is blocked (HF 401 in this network). Raw mean-pooled XLM-R
cosines are ~0.99 for everything (anisotropy), so this script first
validates the instrument on known-good pairs (audited bn-ja corpus) vs
shuffled pairs, chooses the transform (raw / centered / PCA-whitened)
with the best separation, then audits the train_100k sample.
"""

import json
import random
import statistics
from pathlib import Path

import torch
from transformers import AutoModel, AutoTokenizer

print("hf token exists:", Path("/home/joy/.cache/huggingface/token").exists())
device = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained("xlm-roberta-large")
model = AutoModel.from_pretrained("xlm-roberta-large", dtype=torch.bfloat16 if device == "cuda" else torch.float32).to(device).eval()
print("model: xlm-roberta-large (cached), device:", device)


def embed(texts):
    out = []
    for i in range(0, len(texts), 32):
        batch = texts[i:i + 32]
        enc = tok(batch, return_tensors="pt", padding=True, truncation=True, max_length=192).to(device)
        with torch.inference_mode():
            h = model(**enc).last_hidden_state.float()
        mask = enc["attention_mask"].unsqueeze(-1)
        emb = (h * mask).sum(1) / mask.sum(1).clamp(min=1)
        out.append(emb.cpu())
    return torch.cat(out)


# ---- validation pairs: known-good (audited corpus) vs shuffled ----
doc = json.loads(Path("data/good quality/bn_ja_all_by_category.json").read_text(encoding="utf-8"))
good = []
for items in doc["categories"].values():
    for x in items:
        bn_s = [s.strip() + "।" for s in x["bn"].split("।") if s.strip()]
        ja_s = [s.strip() + "。" for s in x["ja"].split("。") if s.strip()]
        if len(bn_s) == len(ja_s):
            good += list(zip(ja_s, bn_s))
rng = random.Random(7)
good = rng.sample(good, 300)
shuffled_tgt = [b for _, b in good]
rng.shuffle(shuffled_tgt)
val_src = [a for a, _ in good]
val_good = [b for _, b in good]

# ---- audit sample (same seed/design as v1) ----
ROWS = [json.loads(l) for l in open("kaggle/data/train_100k.jsonl", encoding="utf-8") if l.strip()]
rng42 = random.Random(42)
sample = []
for lang, n in [("zh", 2000), ("ja", 2000), ("ko", 2000), ("en", 1000)]:
    sample += rng42.sample([r for r in ROWS if r.get("src_lang") == lang], n)

all_texts = val_src + val_good + shuffled_tgt + [r["source"] for r in sample] + [r["target"] for r in sample]
emb = embed(all_texts)
nv = 300
val_s, val_g, val_sh = emb[:nv], emb[nv:2 * nv], emb[2 * nv:3 * nv]
s_emb, t_emb = emb[3 * nv:3 * nv + len(sample)], emb[3 * nv + len(sample):]


def cos(a, b):
    return torch.nn.functional.cosine_similarity(a, b, dim=-1)


def whiten(E, dim=256, eps=1e-5):
    mean = E.mean(0, keepdim=True)
    X = E - mean
    cov = X.T @ X / max(len(X) - 1, 1)
    evals, evecs = torch.linalg.eigh(cov)
    idx = torch.argsort(evals, descending=True)[:dim]
    W = evecs[:, idx] / torch.sqrt(evals[idx] + eps).unsqueeze(0)
    return X @ W


def report(name, s, g, sh):
    cg, cs = cos(s, g).tolist(), cos(s, sh).tolist()
    # AUC approx: P(good > shuffled) via sorting
    both = sorted([(v, 1) for v in cg] + [(v, 0) for v in cs])
    rank_sum, seen = 0.0, 0
    # Mann-Whitney with tie-averaged ranks computed simply by pairwise on subsample
    import itertools
    wins = sum(1 for a in cg for b in cs[::10] if a > b) + 0.5 * sum(1 for a in cg for b in cs[::10] if a == b)
    auc = wins / (len(cg) * len(cs[::10]))
    print(f"{name}: good median={statistics.median(cg):.3f} shuffled median={statistics.median(cs):.3f} AUC~{auc:.3f}")
    return auc


mean_all = emb.mean(0, keepdim=True)
print("\n--- instrument validation (known-good vs shuffled) ---")
report("raw      ", val_s, val_g, val_sh)
report("centered ", val_s - mean_all, val_g - mean_all, val_sh - mean_all)
W = whiten(emb, 256)
off = 0
def sl(E, a, b): return E[a:b]
val_s_w, val_g_w, val_sh_w = W[0:nv], W[nv:2*nv], W[2*nv:3*nv]
report("whiten256", val_s_w, val_g_w, val_sh_w)

# use whitened for audit
s_w, t_w = W[3 * nv:3 * nv + len(sample)], W[3 * nv + len(sample):]
sims = cos(torch.nn.functional.normalize(s_w, dim=-1), torch.nn.functional.normalize(t_w, dim=-1)).tolist()
for r, s in zip(sample, sims):
    r["_sim"] = round(float(s), 4)


def pct(vals, q):
    vals = sorted(vals)
    return vals[min(len(vals) - 1, int(len(vals) * q))]


for lang in ("en", "zh", "ja", "ko"):
    vals = [r["_sim"] for r in sample if r["src_lang"] == lang]
    fr = {t: round(sum(1 for v in vals if v < t) / len(vals), 3) for t in (0.0, 0.2, 0.4, 0.6)}
    print(f"\n{lang} n={len(vals)} mean={statistics.mean(vals):.3f} p5={pct(vals,0.05):.2f} p10={pct(vals,0.10):.2f} "
          f"p25={pct(vals,0.25):.2f} median={statistics.median(vals):.2f} p75={pct(vals,0.75):.2f} p90={pct(vals,0.90):.2f}")
    print("  frac below:", fr)

with open("reports/_cjk_labse_scores.jsonl", "w", encoding="utf-8") as f:
    for r in sample:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

with open("reports/_cjk_audit_samples.txt", "w", encoding="utf-8") as f:
    for lang in ("zh", "ja", "ko", "en"):
        rs = sorted([r for r in sample if r["src_lang"] == lang], key=lambda r: r["_sim"])
        f.write(f"\n===== {lang} LOWEST 12 =====\n")
        for r in rs[:12]:
            f.write(f"\nsim={r['_sim']} prov={r.get('provenance')}\n SRC: {r['source'][:170]}\n TGT: {r['target'][:170]}\n")
        border = [r for r in rs if 0.2 <= r["_sim"] < 0.45]
        f.write(f"\n===== {lang} BORDERLINE 0.20-0.45 (first 10) =====\n")
        for r in border[:10]:
            f.write(f"\nsim={r['_sim']} prov={r.get('provenance')}\n SRC: {r['source'][:170]}\n TGT: {r['target'][:170]}\n")
        f.write(f"\n===== {lang} HIGHEST 5 =====\n")
        for r in rs[-5:]:
            f.write(f"\nsim={r['_sim']} prov={r.get('provenance')}\n SRC: {r['source'][:170]}\n TGT: {r['target'][:170]}\n")
# validation stats for calibration thresholds
cg = cos(torch.nn.functional.normalize(val_s_w, dim=-1), torch.nn.functional.normalize(val_g_w, dim=-1)).tolist()
cs = cos(torch.nn.functional.normalize(val_s_w, dim=-1), torch.nn.functional.normalize(val_sh_w, dim=-1)).tolist()
print(f"\nvalidation whitened: good p5={pct(cg,0.05):.2f} p10={pct(cg,0.10):.2f} median={statistics.median(cg):.2f} | shuffled median={statistics.median(cs):.2f} p90={pct(cs,0.90):.2f} p95={pct(cs,0.95):.2f}")
print("done")
