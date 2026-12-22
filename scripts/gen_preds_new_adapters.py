#!/usr/bin/env python3
"""Generate FLORES devtest predictions for a new PEFT adapter (local RTX 2050)."""
import argparse
import json
import time
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, T5Tokenizer

ROOT = Path("/home/joy/projects/onucom")
LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}

ap = argparse.ArgumentParser()
ap.add_argument("--adapter", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--langs", default="en,zh,ja,ko")
ap.add_argument("--n", type=int, default=200)
ap.add_argument("--batch", type=int, default=4)
ap.add_argument("--beams", type=int, default=2)
args = ap.parse_args()

tok = T5Tokenizer.from_pretrained(str(ROOT / "models" / "mt5-base"))
base = AutoModelForSeq2SeqLM.from_pretrained(
    str(ROOT / "models" / "mt5-base"), torch_dtype=torch.float16
).to("cuda")
model = PeftModel.from_pretrained(base, str(Path(args.adapter).resolve())).to("cuda").eval()

out_path = Path(args.out)
if not out_path.is_absolute():
    out_path = ROOT / out_path
out_path.parent.mkdir(parents=True, exist_ok=True)

t0 = time.time()
with out_path.open("w", encoding="utf-8") as fout:
    for lang in args.langs.split(","):
        rows = [json.loads(l) for l in open(ROOT / f"data/eval/flores200_{lang}_devtest.jsonl", encoding="utf-8") if l.strip()][: args.n]
        print(f"{lang}: {len(rows)} rows", flush=True)
        for start in range(0, len(rows), args.batch):
            batch = rows[start:start + args.batch]
            texts = [f"translate {LANGS[lang]} to Bengali: " + r["source"] for r in batch]
            enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=160).to("cuda")
            with torch.inference_mode():
                gen = model.generate(
                    **enc,
                    max_new_tokens=128,
                    num_beams=args.beams,
                    no_repeat_ngram_size=3,
                )
            preds = tok.batch_decode(gen, skip_special_tokens=True)
            for i, (r, p) in enumerate(zip(batch, preds)):
                idx = start + i
                rec = {
                    "id": f"flores-devtest-{lang}-{idx}",
                    "src_lang": lang,
                    "tgt_lang": "bn",
                    "source": r["source"],
                    "target": r["target"],
                    "pred": p,
                }
                fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fout.flush()
            if start % (args.batch * 10) == 0:
                print(f"  {lang} {start + len(batch)}/{len(rows)}  {time.time() - t0:.0f}s", flush=True)
print(f"done in {time.time() - t0:.0f}s -> {out_path}", flush=True)
