#!/usr/bin/env python3
"""GPU-accelerated LaBSE (fp16) semantic scoring for en-bn clean candidates.

Calibrates cosine-similarity thresholds on FLORES devtest (eng_Latn <-> ben_Beng),
then streams data/unified/filtered/en-bn/en_bn_clean_candidates.jsonl in batches,
writing high-confidence, borderline, and low-confidence splits with resume support.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import time
from pathlib import Path

import torch
from transformers import AutoModel, AutoTokenizer

DEFAULT_INPUT = Path("data/unified/filtered/en-bn/en_bn_clean_candidates.jsonl")
DEFAULT_OUT_DIR = Path("data/unified/filtered/en-bn")
DEFAULT_REPORT = Path("data/unified/reports/en_bn_labse_summary.json")
FLORES_EN = Path("data/eval/flores/devtest/eng_Latn.jsonl")
FLORES_BN = Path("data/eval/flores/devtest/ben_Beng.jsonl")
MODEL_NAME = "sentence-transformers/LaBSE"


def load_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]


@torch.inference_mode()
def embed_batch(texts: list[str], tok, model, device: str, max_length: int) -> torch.Tensor:
    enc = tok(
        texts,
        return_tensors="pt",
        padding=True,
        truncation=True,
        max_length=max_length,
    ).to(device)
    out = model(**enc)
    # LaBSE uses pooler_output (CLS + tanh) or mean pooling; pooler_output is standard for sentence-transformers/LaBSE
    emb = out.pooler_output if getattr(out, "pooler_output", None) is not None else out.last_hidden_state[:, 0]
    return torch.nn.functional.normalize(emb.float(), p=2, dim=-1)


def calibrate_flores(tok, model, device: str, max_length: int) -> dict:
    if not FLORES_EN.exists() or not FLORES_BN.exists():
        return {"high_thr": 0.70, "low_thr": 0.50, "calibrated": False}
    bn_map = {r.get("id", r.get("sentence_id")): r for r in load_jsonl(FLORES_BN)}
    pairs = []
    for r in load_jsonl(FLORES_EN):
        k = r.get("id", r.get("sentence_id"))
        if k in bn_map:
            s = r.get("source", r.get("text", ""))
            t = bn_map[k].get("target", bn_map[k].get("text", ""))
            if s and t:
                pairs.append((s, t))
    en_emb = torch.cat([embed_batch([p[0] for p in pairs[i:i+128]], tok, model, device, max_length) for i in range(0, len(pairs), 128)])
    bn_emb = torch.cat([embed_batch([p[1] for p in pairs[i:i+128]], tok, model, device, max_length) for i in range(0, len(pairs), 128)])
    good = sorted((en_emb * bn_emb).sum(dim=-1).tolist())
    rng = random.Random(42)
    idx = list(range(len(pairs)))
    rng.shuffle(idx)
    bad = sorted((en_emb * bn_emb[idx]).sum(dim=-1).tolist())

    def pct(vals: list[float], q: float) -> float:
        return round(vals[min(len(vals) - 1, int(len(vals) * q))], 4)

    return {
        "calibrated": True,
        "flores_pairs": len(pairs),
        "good_p05": pct(good, 0.05),
        "good_p10": pct(good, 0.10),
        "good_p25": pct(good, 0.25),
        "good_p50": round(statistics.median(good), 4),
        "bad_p95": pct(bad, 0.95),
        "bad_p99": pct(bad, 0.99),
        "high_thr": max(0.65, pct(good, 0.15)),
        "low_thr": max(0.45, pct(bad, 0.99)),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    ap.add_argument("--batch-size", type=int, default=256)
    ap.add_argument("--max-length", type=int, default=128)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument(
        "--gpu-frac",
        type=float,
        default=1.0,
        help="Target GPU duty cycle (0,1]; e.g. 0.5 sleeps as long as each batch took, halving average GPU use",
    )
    ap.add_argument("--fresh", action="store_true", help="Ignore existing checkpoint and start from scratch")
    args = ap.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    print(f"Loading {MODEL_NAME} on {device} ({dtype})...")
    tok = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AutoModel.from_pretrained(MODEL_NAME, torch_dtype=dtype).to(device).eval()

    cal = calibrate_flores(tok, model, device, args.max_length)
    high_thr = cal["high_thr"]
    low_thr = cal["low_thr"]
    print("FLORES calibration:", json.dumps(cal))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    ckpt_path = args.out_dir / "en_bn_labse.ckpt.json"

    start_line = 0
    counts = {"high": 0, "borderline": 0, "low": 0}
    mode = "w"
    if not args.fresh and ckpt_path.exists():
        ck = json.loads(ckpt_path.read_text(encoding="utf-8"))
        start_line = ck.get("processed", 0)
        counts = ck.get("counts", counts)
        mode = "a"
        print(f"Auto-resuming from line {start_line:,}...")

    f_high = (args.out_dir / "en_bn_labse_high.jsonl").open(mode, encoding="utf-8")
    f_bord = (args.out_dir / "en_bn_labse_borderline.jsonl").open(mode, encoding="utf-8")
    f_low = (args.out_dir / "en_bn_labse_low.jsonl").open(mode, encoding="utf-8")

    t0 = time.time()
    processed = start_line
    ckpt_every = args.batch_size * 40
    next_ckpt = (start_line // ckpt_every + 1) * ckpt_every
    next_log = (start_line // 100_000 + 1) * 100_000
    batch: list[dict] = []

    def flush(b: list[dict]) -> None:
        nonlocal processed, next_ckpt, next_log
        if not b:
            return
        t_batch = time.time()
        se = embed_batch([r["source"] for r in b], tok, model, device, args.max_length)
        te = embed_batch([r["target"] for r in b], tok, model, device, args.max_length)
        sims = (se * te).sum(dim=-1).tolist()
        for r, sc in zip(b, sims):
            sc_r = round(float(sc), 4)
            r["labse_score"] = sc_r
            line_out = json.dumps(r, ensure_ascii=False) + "\n"
            if sc_r >= high_thr:
                f_high.write(line_out)
                counts["high"] += 1
            elif sc_r >= low_thr:
                f_bord.write(line_out)
                counts["borderline"] += 1
            else:
                f_low.write(line_out)
                counts["low"] += 1
        processed += len(b)
        if 0 < args.gpu_frac < 1:
            busy = time.time() - t_batch
            time.sleep(busy * (1 - args.gpu_frac) / args.gpu_frac)
        if processed >= next_ckpt:
            ckpt_path.write_text(json.dumps({"processed": processed, "counts": counts}), encoding="utf-8")
            next_ckpt = (processed // ckpt_every + 1) * ckpt_every
        if processed >= next_log:
            dt = time.time() - t0
            rate = (processed - start_line) / max(dt, 0.1)
            print(
                f"processed={processed:,} ({rate:.0f} rows/s) counts={counts}",
                flush=True,
            )
            next_log = (processed // 100_000 + 1) * 100_000

    with args.input.open(encoding="utf-8") as fin:
        for idx, line in enumerate(fin):
            if idx < start_line or not line.strip():
                continue
            if args.limit and (processed + len(batch) - start_line) >= args.limit:
                break
            batch.append(json.loads(line))
            if len(batch) >= args.batch_size:
                flush(batch)
                batch.clear()
        flush(batch)

    f_high.close()
    f_bord.close()
    f_low.close()
    ckpt_path.write_text(json.dumps({"processed": processed, "counts": counts}), encoding="utf-8")

    summary = {
        "model": MODEL_NAME,
        "device": device,
        "calibration": cal,
        "processed": processed,
        "counts": counts,
        "elapsed_s": round(time.time() - t0, 1),
    }
    args.report.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"FINISHED processed={processed:,}", flush=True)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
