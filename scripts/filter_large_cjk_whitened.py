"""Filter CJK pairs in large *_clean.jsonl mixes using whitened XLM-R alignment score (>= 0.20).

Deduplicates embedding work across train_v1_balanced_clean, release_v1_train_clean,
and research_v1_train_clean (which share the same CJK pool), embeds on GPU with
local cached xlm-roberta-large, calibrates on FLORES devtest, and updates each
*_clean.jsonl atomically (all English rows kept, CJK rows filtered by align_score >= 0.20).
"""

from __future__ import annotations

import json
import os
import random
from collections import Counter
from pathlib import Path

import torch
from transformers import AutoModel, AutoTokenizer

THR = 0.20
TARGETS = [
    Path("data/processed/train_v1_balanced_clean.jsonl"),
    Path("data/processed/release_v1_train_clean.jsonl"),
    Path("data/processed/research_v1_train_clean.jsonl"),
]


def load_jsonl(p: Path) -> list[dict]:
    with p.open(encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def main() -> None:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.bfloat16 if device == "cuda" else torch.float32
    print(f"device={device} dtype={dtype}", flush=True)

    tok = AutoTokenizer.from_pretrained("xlm-roberta-large", local_files_only=True)
    model = AutoModel.from_pretrained("xlm-roberta-large", dtype=dtype, local_files_only=True).to(device).eval()

    def embed(texts: list[str], batch_size: int = 64) -> torch.Tensor:
        out = []
        for i in range(0, len(texts), batch_size):
            enc = tok(
                texts[i : i + batch_size],
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=192,
            ).to(device)
            with torch.inference_mode():
                h = model(**enc).last_hidden_state.float()
            mask = enc["attention_mask"].unsqueeze(-1)
            out.append(((h * mask).sum(1) / mask.sum(1).clamp(min=1)).cpu())
            if (i // batch_size) % 250 == 0:
                print(f"  embedded {min(i + batch_size, len(texts)):,}/{len(texts):,}", flush=True)
        return torch.cat(out, dim=0)

    # 1. Collect unique CJK pairs across all targets
    unique_cjk: list[tuple[str, str, str]] = []
    seen_cjk: set[tuple[str, str, str]] = set()
    for p in TARGETS:
        if not p.exists():
            continue
        with p.open(encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                sl = r.get("src_lang")
                if sl in ("zh", "ja", "ko"):
                    key = (sl, r["source"], r["target"])
                    if key not in seen_cjk:
                        seen_cjk.add(key)
                        unique_cjk.append(key)
    print(f"Unique CJK pairs to score: {len(unique_cjk):,}", flush=True)

    # 2. FLORES calibration pairs
    bn = {r.get("id", r.get("sentence_id")): r for r in load_jsonl(Path("data/eval/flores/devtest/ben_Beng.jsonl"))}
    flores: dict[str, list[tuple[str, str]]] = {}
    for lang, fn in [("zh", "cmn_Hans.jsonl"), ("ja", "jpn_Jpan.jsonl"), ("ko", "kor_Hang.jsonl")]:
        pairs = []
        for r in load_jsonl(Path(f"data/eval/flores/devtest/{fn}"))[:400]:
            k = r.get("id", r.get("sentence_id"))
            if k in bn:
                pairs.append((r.get("source", r.get("text", "")), bn[k].get("target", bn[k].get("text", ""))))
        flores[lang] = pairs

    texts: list[str] = []
    for lang in ("zh", "ja", "ko"):
        texts += [a for a, _ in flores[lang]] + [b for _, b in flores[lang]]
    texts += [s for _, s, _ in unique_cjk] + [t for _, _, t in unique_cjk]
    print(f"Total sentences to embed: {len(texts):,}", flush=True)

    emb = embed(texts)

    # 3. PCA-whitening (256d)
    mean = emb.mean(0, keepdim=True)
    X = emb - mean
    cov = X.T @ X / max(len(X) - 1, 1)
    evals, evecs = torch.linalg.eigh(cov)
    idx = torch.argsort(evals, descending=True)[:256]
    Wm = evecs[:, idx] / torch.sqrt(evals[idx] + 1e-5).unsqueeze(0)
    H = torch.nn.functional.normalize(X @ Wm, dim=-1)

    def cos(a: torch.Tensor, b: torch.Tensor) -> list[float]:
        return torch.nn.functional.cosine_similarity(a, b, dim=-1).tolist()

    rng = random.Random(7)
    pos = 0
    cal_stats = {}
    for lang in ("zh", "ja", "ko"):
        n = len(flores[lang])
        fs, ft = H[pos : pos + n], H[pos + n : pos + 2 * n]
        pos += 2 * n
        good = cos(fs, ft)
        shuf = list(range(n))
        rng.shuffle(shuf)
        bad = cos(fs, ft[shuf])
        g_keep = sum(1 for v in good if v >= THR) / len(good)
        b_keep = sum(1 for v in bad if v >= THR) / len(bad)
        cal_stats[lang] = {"good_keep": round(g_keep, 3), "shuffled_keep": round(b_keep, 3)}
        print(f"  {lang} FLORES-good keep@{THR}: {g_keep:.3f} | shuffled keep@{THR}: {b_keep:.3f}", flush=True)

    n_cjk = len(unique_cjk)
    s_emb, t_emb = H[pos : pos + n_cjk], H[pos + n_cjk :]
    sims = cos(s_emb, t_emb)
    score_map = {unique_cjk[i]: round(float(sims[i]), 4) for i in range(n_cjk)}

    # 4. Filter each target file atomically
    summaries = []
    for p in TARGETS:
        if not p.exists():
            continue
        tmp = p.with_suffix(".jsonl.tmp")
        stats: Counter[str] = Counter()
        cjk_kept: Counter[str] = Counter()
        cjk_drop: Counter[str] = Counter()
        with p.open("r", encoding="utf-8") as fin, tmp.open("w", encoding="utf-8") as fout:
            for line in fin:
                r = json.loads(line)
                sl = r.get("src_lang")
                if sl in ("zh", "ja", "ko"):
                    sc = score_map[(sl, r["source"], r["target"])]
                    if sc >= THR:
                        r["align_score"] = sc
                        fout.write(json.dumps(r, ensure_ascii=False) + "\n")
                        cjk_kept[sl] += 1
                        stats["kept_cjk"] += 1
                    else:
                        cjk_drop[sl] += 1
                        stats["dropped_cjk"] += 1
                else:
                    fout.write(line)
                    stats["kept_en"] += 1
        os.replace(tmp, p)
        total_out = stats["kept_en"] + stats["kept_cjk"]
        info = {
            "file": str(p),
            "kept_total": total_out,
            "kept_en": stats["kept_en"],
            "kept_cjk": dict(cjk_kept),
            "dropped_cjk": dict(cjk_drop),
        }
        summaries.append(info)
        print(f"{p.name}: total={total_out:,} (en={stats['kept_en']:,}, cjk_kept={dict(cjk_kept)}, cjk_drop={dict(cjk_drop)})", flush=True)

    out_sum = Path("data/processed/large_cjk_whitened_summary.json")
    out_sum.write_text(
        json.dumps({"threshold": THR, "calibration": cal_stats, "files": summaries}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print("Wrote summary:", out_sum, flush=True)


if __name__ == "__main__":
    main()
