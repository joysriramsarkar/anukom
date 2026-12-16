"""CJK corpus quality audit: LaBSE cosine alignment on train_100k samples.

Samples 2000 pairs per CJK language (zh/ja/ko) + 1000 en control from
kaggle/data/train_100k.jsonl, embeds with LaBSE (fallback: xlm-roberta-large
mean-pooling), reports score distributions and dumps low/borderline/high
samples for manual judgement.
"""

import collections
import json
import random
import statistics
from pathlib import Path

import torch
from transformers import AutoModel, AutoTokenizer

ROWS = [json.loads(l) for l in open("kaggle/data/train_100k.jsonl", encoding="utf-8") if l.strip()]
print("total rows:", len(ROWS))
for lang in ("en", "zh", "ja", "ko"):
    prov = collections.Counter(r.get("provenance") for r in ROWS if r.get("src_lang") == lang)
    print(f"{lang} provenance:", dict(prov))

rng = random.Random(42)
sample = []
for lang, n in [("zh", 2000), ("ja", 2000), ("ko", 2000), ("en", 1000)]:
    pool = [r for r in ROWS if r.get("src_lang") == lang]
    sample += rng.sample(pool, n)
print("sample:", len(sample))

device = "cuda" if torch.cuda.is_available() else "cpu"
try:
    tok = AutoTokenizer.from_pretrained("facebook/LaBSE")
    model = AutoModel.from_pretrained("facebook/LaBSE", torch_dtype=torch.bfloat16 if device == "cuda" else torch.float32)
    MODEL_NAME = "facebook/LaBSE"
except Exception as e:
    print("LaBSE load failed, falling back to xlm-roberta-large:", repr(e)[:200])
    tok = AutoTokenizer.from_pretrained("xlm-roberta-large")
    model = AutoModel.from_pretrained("xlm-roberta-large", torch_dtype=torch.bfloat16 if device == "cuda" else torch.float32)
    MODEL_NAME = "xlm-roberta-large"
model = model.to(device).eval()
print("model:", MODEL_NAME, "device:", device)


def embed(texts):
    out = []
    for i in range(0, len(texts), 32):
        batch = texts[i:i + 32]
        enc = tok(batch, return_tensors="pt", padding=True, truncation=True, max_length=192).to(device)
        with torch.inference_mode():
            h = model(**enc).last_hidden_state.float()
        mask = enc["attention_mask"].unsqueeze(-1)
        emb = (h * mask).sum(1) / mask.sum(1).clamp(min=1)
        emb = torch.nn.functional.normalize(emb, dim=-1)
        out.append(emb.cpu())
        if (i // 32) % 50 == 0:
            print(f"  embedded {i + len(batch)}/{len(texts)}", flush=True)
    return torch.cat(out)


src_emb = embed([r["source"] for r in sample])
tgt_emb = embed([r["target"] for r in sample])
sims = (src_emb * tgt_emb).sum(-1).tolist()
for r, s in zip(sample, sims):
    r["_sim"] = round(float(s), 4)

def pct(vals, q):
    vals = sorted(vals)
    return vals[min(len(vals) - 1, int(len(vals) * q))]

for lang in ("en", "zh", "ja", "ko"):
    vals = [r["_sim"] for r in sample if r["src_lang"] == lang]
    fr = {t: sum(1 for v in vals if v < t) / len(vals) for t in (0.5, 0.6, 0.7, 0.8)}
    print(f"\n{lang} n={len(vals)} mean={statistics.mean(vals):.3f} "
          f"p5={pct(vals,0.05):.2f} p10={pct(vals,0.10):.2f} p25={pct(vals,0.25):.2f} "
          f"median={statistics.median(vals):.2f} p75={pct(vals,0.75):.2f} p90={pct(vals,0.90):.2f}")
    print("  frac below:", {t: round(f, 3) for t, f in fr.items()})

with open("reports/_cjk_labse_scores.jsonl", "w", encoding="utf-8") as f:
    for r in sample:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

with open("reports/_cjk_audit_samples.txt", "w", encoding="utf-8") as f:
    for lang in ("zh", "ja", "ko", "en"):
        rs = sorted([r for r in sample if r["src_lang"] == lang], key=lambda r: r["_sim"])
        f.write(f"\n===== {lang} LOWEST 12 =====\n")
        for r in rs[:12]:
            f.write(f"\nsim={r['_sim']} prov={r.get('provenance')}\n SRC: {r['source'][:160]}\n TGT: {r['target'][:160]}\n")
        border = [r for r in rs if 0.6 <= r["_sim"] < 0.75]
        f.write(f"\n===== {lang} BORDERLINE 0.60-0.75 (first 10) =====\n")
        for r in border[:10]:
            f.write(f"\nsim={r['_sim']} prov={r.get('provenance')}\n SRC: {r['source'][:160]}\n TGT: {r['target'][:160]}\n")
        f.write(f"\n===== {lang} HIGHEST 5 =====\n")
        for r in rs[-5:]:
            f.write(f"\nsim={r['_sim']} prov={r.get('provenance')}\n SRC: {r['source'][:160]}\n TGT: {r['target'][:160]}\n")
print("done. model used:", MODEL_NAME)
