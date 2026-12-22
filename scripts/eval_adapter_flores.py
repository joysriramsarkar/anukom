#!/usr/bin/env python3
"""Evaluate a saved mT5 LoRA adapter on FLORES dev (200 sents/lang).

Usage: python eval_adapter_flores.py <adapter_dir> [base_model] [n]
Writes eval_report.json next to the adapter directory.
"""
import json
import sys
from pathlib import Path

import sacrebleu
import torch
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

ADAPTER = Path(sys.argv[1])
BASE = sys.argv[2] if len(sys.argv) > 2 else "google/mt5-base"
N = int(sys.argv[3]) if len(sys.argv) > 3 else 200
LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}
device = "cuda" if torch.cuda.is_available() else "cpu"

tok = AutoTokenizer.from_pretrained(BASE)
model = AutoModelForSeq2SeqLM.from_pretrained(BASE, torch_dtype=torch.float32).to(device)
model = PeftModel.from_pretrained(model, str(ADAPTER)).to(device)
model.eval()
model.config.use_cache = True

out = {}
for lang, name in LANGS.items():
    path = Path(f"data/eval/flores200_{lang}_dev.jsonl")
    rows = [json.loads(l) for l in path.open(encoding="utf-8") if l.strip()][:N]
    preds = []
    for i in range(0, len(rows), 8):
        batch = rows[i : i + 8]
        texts = [f"translate {name} to Bengali: " + r["source"] for r in batch]
        enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=256).to(device)
        with torch.inference_mode():
            gen = model.generate(**enc, max_new_tokens=128, num_beams=2, no_repeat_ngram_size=3)
        preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
    refs = [r["target"] for r in rows]
    out[lang] = {
        "n": len(rows),
        "chrF++": sacrebleu.corpus_chrf(preds, [refs], word_order=2).score,
        "BLEU": sacrebleu.corpus_bleu(preds, [refs]).score,
        "sample_pred": preds[0],
        "sample_ref": refs[0],
    }
    print(lang, {k: out[lang][k] for k in ("n", "chrF++", "BLEU")}, flush=True)

(ADAPTER / "eval_report.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print("written", ADAPTER / "eval_report.json", flush=True)
