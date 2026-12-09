#!/usr/bin/env python3
"""Evaluate a seq2seq translation model on aligned Anukom JSONL.

Examples:
  python eval/eval_seq2seq.py --family nllb --model models/nllb-600m \
      --test data/eval/flores200_en_devtest.jsonl --limit 50
  python eval/eval_seq2seq.py --family mt5 --model models/mt5-base \
      --test data/eval/flores200_en_devtest.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import sacrebleu
import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from anukom.config import lang_code

LANG_NAME = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}


def load_rows(path: Path, limit: int = 0) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
                if limit and len(rows) >= limit:
                    break
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", choices=["nllb", "mt5", "madlad", "mbart"], required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--beams", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-length", type=int, default=256)
    ap.add_argument("--device", default="auto")
    ap.add_argument("--comet", action="store_true")
    args = ap.parse_args()

    device = args.device
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"device={device} family={args.family} model={args.model}")

    rows = load_rows(ROOT / args.test, args.limit)
    print(f"test rows: {len(rows)}")
    src_lang = rows[0]["src_lang"]
    print(f"src_lang={src_lang}")

    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForSeq2SeqLM.from_pretrained(args.model, torch_dtype=torch.float32).to(device).eval()

    preds: list[str] = []
    t0 = time.time()
    for i in range(0, len(rows), args.batch):
        batch = rows[i : i + args.batch]
        texts = [r["source"] for r in batch]
        if args.family == "nllb":
            tok.src_lang = lang_code(src_lang, "nllb")
            enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=args.max_length).to(device)
            bos = tok.convert_tokens_to_ids(lang_code("bn", "nllb"))
            gen = model.generate(
                **enc, forced_bos_token_id=bos, num_beams=args.beams,
                max_new_tokens=args.max_length, no_repeat_ngram_size=3,
            )
        elif args.family == "mt5":
            pref = f"translate {LANG_NAME[src_lang]} to Bengali: "
            enc = tok([pref + t for t in texts], return_tensors="pt", padding=True, truncation=True, max_length=args.max_length).to(device)
            gen = model.generate(**enc, num_beams=args.beams, max_new_tokens=args.max_length, no_repeat_ngram_size=3)
        elif args.family == "madlad":
            enc = tok([f"<2bn> {t}" for t in texts], return_tensors="pt", padding=True, truncation=True, max_length=args.max_length).to(device)
            gen = model.generate(**enc, num_beams=args.beams, max_new_tokens=args.max_length, no_repeat_ngram_size=3)
        else:  # mbart
            tok.src_lang = lang_code(src_lang, "mbart")
            enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=args.max_length).to(device)
            gen = model.generate(
                **enc, forced_bos_token_id=tok.convert_tokens_to_ids(lang_code("bn", "mbart")),
                num_beams=args.beams, max_new_tokens=args.max_length,
            )
        preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
        print(f"  {min(i + args.batch, len(rows))}/{len(rows)}  {time.time() - t0:.1f}s", flush=True)

    refs = [r["target"] for r in rows]
    chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2)
    bleu = sacrebleu.corpus_bleu(preds, [refs])
    print(f"\nchrF++ = {chrf.score:.2f}")
    print(f"BLEU   = {bleu.score:.2f}")
    print(f"latency/sentence = {(time.time() - t0) / max(len(rows), 1):.3f}s")

    out = args.out or f"reports/preds/{Path(args.model).name}_{Path(args.test).stem}.jsonl"
    out_path = ROOT / out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for r, p in zip(rows, preds):
            f.write(json.dumps({**r, "pred": p}, ensure_ascii=False) + "\n")
    print(f"predictions -> {out_path}")

    if args.comet:
        from comet import download_model, load_from_checkpoint

        ckpt = download_model("Unbabel/wmt22-comet-da")
        comet_model = load_from_checkpoint(ckpt)
        data = [{"src": r["source"], "mt": p, "ref": r["target"]} for r, p in zip(rows, preds)]
        res = comet_model.predict(data, batch_size=8, gpus=0)
        print(f"COMET  = {res.system_score:.4f}")
        (out_path.with_suffix(".metrics.json")).write_text(
            json.dumps({"chrF++": chrf.score, "BLEU": bleu.score, "COMET": res.system_score}, indent=2),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
