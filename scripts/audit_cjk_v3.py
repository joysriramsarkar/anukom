"""CJK audit v3: per-language calibration with FLORES known-good pairs.

Embeds (a) the same seeded train_100k sample as v2 and (b) FLORES devtest
aligned pairs per language (known-good references), fits PCA whitening on
the pooled embeddings, compares distributions, estimates the good fraction
per language by a two-component mixture at several thresholds, and dumps a
random manual-judgement sample.
"""

import glob
import json
import random
import statistics
from pathlib import Path

import torch
from transformers import AutoModel, AutoTokenizer

device = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained("xlm-roberta-large")
model = AutoModel.from_pretrained("xlm-roberta-large", dtype=torch.bfloat16 if device == "cuda" else torch.float32).to(device).eval()
print("model: xlm-roberta-large, device:", device)


def embed(texts):
    out = []
    for i in range(0, len(texts), 32):
        enc = tok(texts[i:i + 32], return_tensors="pt", padding=True, truncation=True, max_length=192).to(device)
        with torch.inference_mode():
            h = model(**enc).last_hidden_state.float()
        mask = enc["attention_mask"].unsqueeze(-1)
        emb = (h * mask).sum(1) / mask.sum(1).clamp(min=1)
        out.append(emb.cpu())
    return torch.cat(out)


def load_jsonl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


# FLORES devtest aligned pairs
print("flores files:", glob.glob("data/eval/flores/devtest/*.jsonl"))
bn = {r.get("id", r.get("sentence_id")): r for r in load_jsonl("data/eval/flores/devtest/ben_Beng.jsonl")}
flores = {}
for lang, fn in [("zh", "cmn_Hans.jsonl"), ("ja", "jpn_Jpan.jsonl"), ("ko", "kor_Hang.jsonl"), ("en", "eng_Latn.jsonl")]:
    rows = load_jsonl(f"data/eval/flores/devtest/{fn}")
    pairs = []
    for r in rows[:400]:
        key = r.get("id", r.get("sentence_id"))
        if key in bn:
            pairs.append((r["source"] if "source" in r else r.get("text", ""), bn[key].get("target", bn[key].get("text", ""))))
    flores[lang] = pairs
    print(lang, "flores pairs:", len(pairs), "sample src:", pairs[0][0][:50] if pairs else None)

# audit sample (same seed as v2)
ROWS = [json.loads(l) for l in open("kaggle/data/train_100k.jsonl", encoding="utf-8") if l.strip()]
rng = random.Random(42)
sample = []
for lang, n in [("zh", 2000), ("ja", 2000), ("ko", 2000), ("en", 1000)]:
    sample += rng.sample([r for r in ROWS if r.get("src_lang") == lang], n)

texts = []
for lang in ("zh", "ja", "ko", "en"):
    texts += [a for a, _ in flores[lang]] + [b for _, b in flores[lang]]
texts += [r["source"] for r in sample] + [r["target"] for r in sample]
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


def pct(vals, q):
    vals = sorted(vals)
    return vals[min(len(vals) - 1, int(len(vals) * q))]


rng7 = random.Random(7)
pos = 0
results = {}
for lang in ("zh", "ja", "ko", "en"):
    n = len(flores[lang])
    fs, ft = H[pos:pos + n], H[pos + n:pos + 2 * n]
    pos += 2 * n
    good = cos(fs, ft)
    shuf_idx = list(range(n)); rng7.shuffle(shuf_idx)
    bad = cos(fs, ft[shuf_idx])
    results[lang] = (good, bad)
    print(f"\n{lang} FLORES-good: median={statistics.median(good):.3f} p10={pct(good,0.1):.2f} p25={pct(good,0.25):.2f} | shuffled median={statistics.median(bad):.3f} p90={pct(bad,0.9):.2f} p95={pct(bad,0.95):.2f}")

audit_sims = {}
base = pos
for j, lang in enumerate(("zh", "ja", "ko", "en")):
    pass
s_emb = H[base:base + len(sample)]
t_emb = H[base + len(sample):base + 2 * len(sample)]
sims = cos(s_emb, t_emb)
for r, s in zip(sample, sims):
    r["_sim"] = round(float(s), 4)
    audit_sims.setdefault(r["src_lang"], []).append(r["_sim"])

for lang in ("en", "zh", "ja", "ko"):
    vals = audit_sims[lang]
    good, bad = results[lang]
    print(f"\n{lang} audit: median={statistics.median(vals):.3f} mean={statistics.mean(vals):.3f} p10={pct(vals,0.1):.2f} p25={pct(vals,0.25):.2f}")
    for t in (0.1, 0.15, 0.2, 0.25):
        fa = sum(1 for v in vals if v < t) / len(vals)
        fg = sum(1 for v in good if v < t) / len(good)
        fb = sum(1 for v in bad if v < t) / len(bad)
        g = (fb - fa) / (fb - fg) if fb != fg else float("nan")
        print(f"  thr={t}: audit<={fa:.3f} good<={fg:.3f} bad<={fb:.3f} -> est. good fraction={g:.2f}")

with open("reports/_cjk_labse_scores.jsonl", "w", encoding="utf-8") as f:
    for r in sample:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

rng9 = random.Random(9)
with open("reports/_cjk_manual_sample.txt", "w", encoding="utf-8") as f:
    for lang, n in [("zh", 75), ("ja", 75), ("ko", 75), ("en", 50)]:
        rs = rng9.sample([r for r in sample if r["src_lang"] == lang], n)
        f.write(f"\n===== {lang} RANDOM MANUAL {n} =====\n")
        for r in rs:
            f.write(f"\nsim={r['_sim']} prov={r.get('provenance')}\n SRC: {r['source'][:170]}\n TGT: {r['target'][:170]}\n")
print("\ndone")
