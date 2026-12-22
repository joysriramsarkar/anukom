#!/usr/bin/env python3
"""Eval resumed adapter on FLORES ja/ko (en/zh already done in train.py eval)."""
import json
from pathlib import Path

import sacrebleu
import torch
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, T5Tokenizer

WORK = Path("/workspace")
OUT = WORK / "output" / "anukom-sft-100k-resume"
LANGS = {"ja": "Japanese", "ko": "Korean"}

tok = T5Tokenizer.from_pretrained(str(OUT))
base = AutoModelForSeq2SeqLM.from_pretrained(str(WORK / "models" / "mt5-base"), torch_dtype=torch.float32).to("cuda")
model = PeftModel.from_pretrained(base, str(OUT)).eval()

metrics = {}
for lang in ["ja", "ko"]:
    rows = [json.loads(l) for l in open(WORK / f"data/eval/flores200_{lang}_devtest.jsonl", encoding="utf-8") if l.strip()]
    print(f"{lang}: {len(rows)} rows", flush=True)
    preds = []
    for i in range(0, len(rows), 8):
        texts = [f"translate {LANGS[lang]} to Bengali: " + r["source"] for r in rows[i:i + 8]]
        enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=160).to("cuda")
        with torch.inference_mode():
            gen = model.generate(**enc, max_new_tokens=128, num_beams=2, no_repeat_ngram_size=3)
        preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
    refs = [r["target"] for r in rows]
    chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
    bleu = sacrebleu.corpus_bleu(preds, [refs]).score
    metrics[lang] = {"n": len(rows), "chrF++": chrf, "BLEU": bleu}
    print(f"{lang}: chrF++ {chrf:.2f} BLEU {bleu:.2f}", flush=True)

(OUT / "metrics_ja_ko.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
print("EVAL DONE", metrics, flush=True)
