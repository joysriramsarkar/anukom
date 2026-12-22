#!/usr/bin/env python3
"""Evaluate the distill (MADLAD synthetic) adapter on FLORES devtest."""
import json, pathlib, sacrebleu, torch
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

ROOT = pathlib.Path("/home/joy/projects/onucom")
ADAPTER = ROOT/"kaggle/output-distill/anukom-distill-v1"
BASE = ROOT/"models/mt5-base"
LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}

def load_rows(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]

def evaluate(model, rows, tag):
    model.eval()
    preds = []
    for i in range(0, len(rows), 8):
        texts = [f"translate {LANGS[r['src_lang']]} to Bengali: " + r["source"] for r in rows[i:i+8]]
        enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=160).to("cuda")
        with torch.inference_mode():
            gen = model.generate(**enc, max_new_tokens=128, num_beams=2, no_repeat_ngram_size=3)
        preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
    refs = [r["target"] for r in rows]
    chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
    bleu = sacrebleu.corpus_bleu(preds, [refs]).score
    empty = sum(1 for p in preds if not p.strip())
    print(f"{tag}: chrF++ {chrf:.2f} BLEU {bleu:.2f} empty {empty}/{len(rows)}", flush=True)
    for r, p in list(zip(rows, preds))[:2]:
        print("  SRC :", r["source"][:90]); print("  PRED:", p[:120]); print("  REF :", r["target"][:120])
    return {"chrf": chrf, "bleu": bleu, "empty": int(empty), "n": len(rows)}

tok = AutoTokenizer.from_pretrained(str(BASE))
base = AutoModelForSeq2SeqLM.from_pretrained(str(BASE), torch_dtype=torch.float16).cuda()
model = PeftModel.from_pretrained(base, str(ADAPTER)).cuda()
model.eval()

results = {}
for lang in ["en", "zh", "ja", "ko"]:
    rows = load_rows(ROOT/f"data/eval/flores200_{lang}_devtest.jsonl")
    results[lang] = evaluate(model, rows, f"distill/{lang}")

import json as J
out = {k: {kk: vv for kk, vv in v.items()} for k, v in results.items()}
(ROOT/"reports/distill_adapter_eval.json").write_text(J.dumps(out, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
print(J.dumps(out, ensure_ascii=False, indent=2))