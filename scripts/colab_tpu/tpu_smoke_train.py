"""Smoke test: mT5-base + LoRA training on the Colab TPU runtime (torch_tpu backend).

The Colab TPU VM ships `torch_tpu` (PyTorch PrivateUse1 "tpu" backend), so plain
PyTorch code runs on TPU with `torch.device("tpu")` -- no torch_xla needed.

Run inside a Colab TPU session:
  python tpu_smoke_train.py --data /content/slice.jsonl --steps 20 --ckpt-dir /content/ckpt
  python tpu_smoke_train.py --data /content/slice.jsonl --steps 40 --ckpt-dir /content/ckpt  # resumes at 20
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import torch
import torch_tpu  # noqa: F401  (registers the "tpu" device)
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}


def load_pairs(path: str | None, limit: int = 256) -> list[tuple[str, str, str]]:
    if not path or not Path(path).exists():
        return [
            ("en", "The government announced new measures to tackle the economic crisis.",
             "সরকার অর্থনৈতিক সংকট মোকাবিলায় নতুন পদক্ষেপ ঘোষণা করেছে।"),
            ("en", "Payment completed. We will send you a confirmation email.",
             "পেমেন্ট সম্পন্ন হয়েছে। আমরা আপনাকে একটি নিশ্চিতকরণ ইমেল পাঠাব।"),
            ("en", "This feature is currently available only in selected regions.",
             "এই সুবিধাটি বর্তমানে শুধু কিছু অঞ্চলে পাওয়া যায়।"),
            ("en", "Please review the warnings carefully before using this product.",
             "এই পণ্য ব্যবহারের আগে সতর্কতাগুলো মনোযোগ দিয়ে পড়ুন।"),
        ]
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if len(rows) >= limit:
                break
            r = json.loads(line)
            rows.append((r.get("src_lang", "en"), r["source"], r["target"]))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=str, default=None)
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--ckpt-dir", type=str, default="/content/ckpt")
    ap.add_argument("--save-every", type=int, default=10)
    ap.add_argument("--lr", type=float, default=1e-3)
    args = ap.parse_args()

    device = torch.device("tpu")
    print("device:", device, torch.tpu.get_device_name(0), flush=True)
    ckpt = Path(args.ckpt_dir)
    ckpt.mkdir(parents=True, exist_ok=True)
    state_path = ckpt / "state.json"

    pairs = load_pairs(args.data)
    print(f"pairs: {len(pairs)}", flush=True)

    tok = AutoTokenizer.from_pretrained("google/mt5-base")
    model = AutoModelForSeq2SeqLM.from_pretrained("google/mt5-base", torch_dtype=torch.float32)
    model.config.use_cache = False
    lora = LoraConfig(
        r=8, lora_alpha=16, lora_dropout=0.05, task_type="SEQ_2_SEQ_LM",
        target_modules=["q", "k", "v", "o", "wi_0", "wi_1", "wo"],
    )
    model = get_peft_model(model, lora)
    model.to(device)
    model.train()

    prompts = [f"translate {LANGS[lang]} to Bengali: {src}" for lang, src, _ in pairs]
    enc = tok(prompts, return_tensors="pt", padding=True, truncation=True, max_length=64)
    labels = tok([t for _, _, t in pairs], return_tensors="pt", padding=True, truncation=True, max_length=64).input_ids
    labels[labels == tok.pad_token_id] = -100
    enc = {k: v.to(device) for k, v in enc.items()}
    labels = labels.to(device)

    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=args.lr, foreach=False)

    start = 0
    if state_path.exists():
        st = json.loads(state_path.read_text())
        start = st["step"]
        sd = torch.load(ckpt / f"step-{start}" / "adapter.pt", map_location="cpu", weights_only=True)
        model.load_state_dict(sd, strict=False)
        osd = torch.load(ckpt / f"step-{start}" / "optim.pt", map_location="cpu", weights_only=True)
        opt.load_state_dict(osd)
        print(f"resumed at step {start}", flush=True)

    n = len(prompts)
    t0 = time.time()
    for step in range(start, args.steps):
        idx = torch.arange((step * args.batch) % n, min((step * args.batch) % n + args.batch, n))
        if len(idx) < 2:
            idx = torch.arange(args.batch)
        out = model(
            input_ids=enc["input_ids"][idx],
            attention_mask=enc["attention_mask"][idx],
            labels=labels[idx],
        )
        out.loss.backward()
        opt.step()
        opt.zero_grad()
        if (step + 1) % 5 == 0:
            print(f"step {step+1}/{args.steps} loss {out.loss.item():.4f} "
                  f"({(step+1-start)/(time.time()-t0):.2f} it/s)", flush=True)
        if (step + 1) % args.save_every == 0:
            save_ckpt(model, opt, ckpt, step + 1, state_path)

    save_ckpt(model, opt, ckpt, args.steps, state_path)
    print(f"DONE step {args.steps} total {time.time()-t0:.1f}s", flush=True)


def save_ckpt(model, opt, ckpt: Path, step: int, state_path: Path) -> None:
    """Save only the trainable LoRA tensors + optimizer state (not the 2.3 GB base)."""
    p = ckpt / f"step-{step}"
    p.mkdir(parents=True, exist_ok=True)
    sd = {k: v.detach().cpu() for k, v in model.state_dict().items() if "lora_" in k}
    torch.save(sd, p / "adapter.pt")
    torch.save(opt.state_dict(), p / "optim.pt")
    state_path.write_text(json.dumps({"step": step}))
    print(f"saved checkpoint {p} ({len(sd)} tensors)", flush=True)


if __name__ == "__main__":
    main()
