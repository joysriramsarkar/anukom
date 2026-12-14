import json
import random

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
        enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=160).to("cuda")
        with torch.inference_mode():
            gen = model.generate(**enc, max_new_tokens=96, num_beams=4, no_repeat_ngram_size=3)
        preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
    refs = [r["target"] for r in rows]
    chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
    bleu = sacrebleu.corpus_bleu(preds, [refs]).score
    exact = sum(1 for p, r in zip(preds, refs) if p.strip() == r.strip())
    empty = sum(1 for p in preds if not p.strip())
    print(f"{tag}: chrF++ {chrf:.2f} BLEU {bleu:.2f} exact {exact}/{len(rows)} empty {empty}", flush=True)
    for r, p in list(zip(rows, preds))[:4]:
        print("  SRC :", r["source"][:80]); print("  PRED:", p[:110]); print("  REF :", r["target"][:110])
    return {"chrf": chrf, "bleu": bleu, "exact": int(exact), "empty": int(empty), "preds": preds}


held = load_rows("data/interim/bnja_heldout_sentences.jsonl")
train_all = load_rows("data/interim/bnja_train_sentences.jsonl")
train_sample = random.Random(42).sample(train_all, 200)

base = AutoModelForSeq2SeqLM.from_pretrained("models/mt5-base", dtype=torch.bfloat16).cuda()
print("=== BASE ===")
r1 = evaluate(base, held, "base/heldout335")
r2 = evaluate(base, train_sample, "base/train200")
del base
torch.cuda.empty_cache()
base2 = AutoModelForSeq2SeqLM.from_pretrained("models/mt5-base", dtype=torch.bfloat16).cuda()
model = PeftModel.from_pretrained(base2, "checkpoints/bnja_sft_v1b").cuda()
print("=== TRAINED bn-ja LoRA (2 epochs) ===")
r3 = evaluate(model, held, "trained/heldout335")
r4 = evaluate(model, train_sample, "trained/train200")
out = {k: {kk: vv for kk, vv in v.items() if kk != "preds"} for k, v in
       {"base_held": r1, "base_train": r2, "trained_held": r3, "trained_train": r4}.items()}
print(json.dumps(out, ensure_ascii=False, indent=2))
with open("reports/_bnja_sft_eval.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
with open("reports/_bnja_sft_preds.jsonl", "w", encoding="utf-8") as f:
    for r, p in zip(held, r3["preds"]):
        f.write(json.dumps({**r, "pred_trained": p}, ensure_ascii=False) + "\n")
