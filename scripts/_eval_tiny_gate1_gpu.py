import json
import time

import sacrebleu
import torch
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

tok = AutoTokenizer.from_pretrained("models/mt5-base")


def load_rows(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def evaluate(model, rows, tag):
    model.eval()
    preds = []
    for i in range(0, len(rows), 16):
        texts = ["translate Japanese to Bengali: " + r["source"] for r in rows[i:i + 16]]
        enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=128).to("cuda")
        with torch.inference_mode():
            gen = model.generate(**enc, max_new_tokens=64, num_beams=4)
        preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
    refs = [r["target"] for r in rows]
    chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
    bleu = sacrebleu.corpus_bleu(preds, [refs]).score
    exact = sum(1 for p, r in zip(preds, refs) if p.strip() == r.strip())
    print(f"{tag}: chrF++ {chrf:.2f} BLEU {bleu:.2f} exact {exact}/{len(rows)}", flush=True)
    for r, p in list(zip(rows, preds))[:4]:
        print("  SRC :", r["source"][:70]); print("  PRED:", p[:95]); print("  REF :", r["target"][:95])
    return {"chrf": chrf, "bleu": bleu, "exact": int(exact)}


train = load_rows("data/interim/_tiny100_train.jsonl")
held = load_rows("data/interim/_tiny20_heldout.jsonl")
base = AutoModelForSeq2SeqLM.from_pretrained("models/mt5-base", torch_dtype=torch.bfloat16).cuda()
print("=== BASE ===")
r1 = evaluate(base, train, "base/train100"); r2 = evaluate(base, held, "base/held20")
del base
torch.cuda.empty_cache()
base2 = AutoModelForSeq2SeqLM.from_pretrained("models/mt5-base", torch_dtype=torch.bfloat16).cuda()
model = PeftModel.from_pretrained(base2, "checkpoints/tiny_gate1_gpu").cuda()
print("=== TRAINED (GPU, 500 steps, lr3e-4) ===")
r3 = evaluate(model, train, "trained/train100"); r4 = evaluate(model, held, "trained/held20")
print(json.dumps({"base_train": r1, "base_held": r2, "trained_train": r3, "trained_held": r4}, ensure_ascii=False, indent=2))
