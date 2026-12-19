#!/usr/bin/env python3
"""Semantic verification and filtering of ko->bn sentence pairs using LaBSE.

Input:  data/good quality/anukom_ko_bn_100001_110000.json
Outputs:
  - data/good quality/anukom_ko_bn_100001_110000_good.json
  - data/good quality/anukom_ko_bn_100001_110000_medium.json
  - data/good quality/anukom_ko_bn_100001_110000_rejected.json
  - reports/ko_bn_100001_110000_semantic_report.txt
"""

import collections
import json
import re
import statistics
import time
from pathlib import Path

import torch
from transformers import AutoModel, AutoTokenizer

ROOT = Path("/home/joy/projects/onucom")
INPUT_PATH = ROOT / "data" / "good quality" / "anukom_ko_bn_100001_110000.json"
OUT_DIR = ROOT / "data" / "good quality"
REPORT_PATH = ROOT / "reports" / "ko_bn_100001_110000_semantic_report.txt"

HANGUL_RE = re.compile(r"[\uac00-\ud7af\u1100-\u11ff\u3130-\u318f]")
BENGALI_RE = re.compile(r"[\u0980-\u09ff]")
DECOMPOSED_NUKTA_RE = re.compile(r"[\u09a1\u09a2\u09af]\u09bc")

GOOD_THRESHOLD = 0.78
MEDIUM_THRESHOLD = 0.65


def pct(vals, q):
    s = sorted(vals)
    return s[min(len(s) - 1, int(len(s) * q))]


def load_labse(device):
    for name in ("sentence-transformers/LaBSE", "facebook/LaBSE"):
        try:
            tok = AutoTokenizer.from_pretrained(name)
            model = AutoModel.from_pretrained(
                name,
                torch_dtype=torch.float16 if device == "cuda" else torch.float32,
            )
            return name, tok, model.to(device).eval()
        except Exception as e:
            print(f"Failed to load {name}: {repr(e)[:160]}", flush=True)
    raise RuntimeError("Could not load LaBSE model")


def embed_texts(texts, tok, model, device, batch_size=128):
    out = []
    t0 = time.time()
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        enc = tok(
            batch,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=160,
        ).to(device)
        with torch.inference_mode():
            res = model(**enc)
            if hasattr(res, "pooler_output") and res.pooler_output is not None:
                emb = res.pooler_output.float()
            else:
                h = res.last_hidden_state.float()
                mask = enc["attention_mask"].unsqueeze(-1)
                emb = (h * mask).sum(1) / mask.sum(1).clamp(min=1)
        emb = torch.nn.functional.normalize(emb, dim=-1)
        out.append(emb.cpu())
        done = i + len(batch)
        if done % 1024 == 0 or done == len(texts):
            print(f"  embedded {done}/{len(texts)} ({time.time() - t0:.1f}s)", flush=True)
    return torch.cat(out, dim=0)


def main():
    print(f"Loading {INPUT_PATH} ...", flush=True)
    with open(INPUT_PATH, "r", encoding="utf-8") as f:
        rows = json.load(f)
    print(f"Total rows: {len(rows)}", flush=True)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model_name, tok, model = load_labse(device)
    print(f"Using model={model_name} device={device}", flush=True)

    ko_texts = [str(r.get("ko", "")).strip() for r in rows]
    bn_texts = [str(r.get("bn", "")).strip() for r in rows]

    print("Embedding Korean sentences ...", flush=True)
    ko_emb = embed_texts(ko_texts, tok, model, device)
    print("Embedding Bengali sentences ...", flush=True)
    bn_emb = embed_texts(bn_texts, tok, model, device)

    sims = (ko_emb * bn_emb).sum(dim=-1).tolist()

    good, medium, rejected = [], [], []
    reasons = collections.Counter()
    nukta_count = 0

    for r, ko, bn, sim in zip(rows, ko_texts, bn_texts, sims):
        item = dict(r)
        sim_r = round(float(sim), 4)
        item["labse_sim"] = sim_r

        reject_reasons = []
        if not ko or not bn:
            reject_reasons.append("empty_text")
        else:
            if not HANGUL_RE.search(ko):
                reject_reasons.append("no_hangul")
            if not BENGALI_RE.search(bn):
                reject_reasons.append("no_bengali")
            if DECOMPOSED_NUKTA_RE.search(bn):
                nukta_count += 1
        if sim_r < MEDIUM_THRESHOLD:
            reject_reasons.append("low_semantic_sim")

        if reject_reasons:
            item["tier"] = "rejected"
            item["reject_reason"] = ",".join(reject_reasons)
            rejected.append(item)
            for rr in reject_reasons:
                reasons[rr] += 1
        elif sim_r >= GOOD_THRESHOLD:
            item["tier"] = "good"
            good.append(item)
        else:
            item["tier"] = "medium"
            medium.append(item)

    stem = INPUT_PATH.stem
    for label, subset in (("good", good), ("medium", medium), ("rejected", rejected)):
        out_path = OUT_DIR / f"{stem}_{label}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(subset, f, ensure_ascii=False, indent=2)
        print(f"Wrote {out_path} ({len(subset)} rows)", flush=True)

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    all_items = good + medium + rejected
    all_items_sorted = sorted(all_items, key=lambda x: x["labse_sim"])

    summary_lines = [
        f"Model: {model_name}",
        f"Total: {len(rows)}",
        f"Thresholds: good >= {GOOD_THRESHOLD}, medium >= {MEDIUM_THRESHOLD}, rejected < {MEDIUM_THRESHOLD}",
        f"Good:     {len(good)} ({len(good)/len(rows)*100:.2f}%)",
        f"Medium:   {len(medium)} ({len(medium)/len(rows)*100:.2f}%)",
        f"Rejected: {len(rejected)} ({len(rejected)/len(rows)*100:.2f}%)",
        f"Reject reasons: {dict(reasons)}",
        f"Decomposed Bengali nukta count: {nukta_count}",
        (
            f"Score stats: mean={statistics.mean(sims):.4f} "
            f"min={min(sims):.4f} p1={pct(sims,0.01):.4f} p5={pct(sims,0.05):.4f} "
            f"p10={pct(sims,0.10):.4f} p25={pct(sims,0.25):.4f} median={statistics.median(sims):.4f} "
            f"p75={pct(sims,0.75):.4f} p90={pct(sims,0.90):.4f} max={max(sims):.4f}"
        ),
        "",
        "=== LOWEST 15 ===",
    ]
    for it in all_items_sorted[:15]:
        summary_lines.append(
            f"[id={it['id']}] sim={it['labse_sim']} tier={it['tier']} reason={it.get('reject_reason','')}\n"
            f"  KO: {it['ko']}\n  BN: {it['bn']}"
        )
    summary_lines.append("\n=== BORDERLINE (0.64-0.68) first 10 ===")
    border = [x for x in all_items_sorted if 0.64 <= x["labse_sim"] <= 0.68]
    for it in border[:10]:
        summary_lines.append(
            f"[id={it['id']}] sim={it['labse_sim']} tier={it['tier']}\n"
            f"  KO: {it['ko']}\n  BN: {it['bn']}"
        )
    summary_lines.append("\n=== HIGHEST 5 ===")
    for it in all_items_sorted[-5:]:
        summary_lines.append(
            f"[id={it['id']}] sim={it['labse_sim']} tier={it['tier']}\n"
            f"  KO: {it['ko']}\n  BN: {it['bn']}"
        )

    report_text = "\n".join(summary_lines) + "\n"
    REPORT_PATH.write_text(report_text, encoding="utf-8")
    print("\n" + "\n".join(summary_lines[:10]), flush=True)
    print(f"Report written to {REPORT_PATH}", flush=True)


if __name__ == "__main__":
    main()
