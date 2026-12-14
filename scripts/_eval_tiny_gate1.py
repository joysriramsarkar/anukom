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
    t0 = time.time()
    for i in range(0, len(rows), 8):
        texts = ["translate Japanese to Bengali: " + r["source"] for r in rows[i:i + 8]]
        enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=128)
        with torch.inference_mode():
            gen = model.generate(**enc, max_new_tokens=64, num_beams=4)
        preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
        print(f"  {tag} {min(i + 8, len(rows))}/{len(rows)} {time.time() - t0:.0f}s", flush=True)
    refs = [r["target"] for r in rows]
    chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
    bleu = sacrebleu.corpus_bleu(preds, [refs]).score
    exact = sum(1 for p, r in zip(preds, refs) if p.strip() == r.strip())
    print(f"{tag}: chrF++ {chrf:.2f} BLEU {bleu:.2f} exact {exact}/{len(rows)}", flush=True)
    for r, p in list(zip(rows, preds))[:3]:
        print("  SRC :", r["source"][:70]); print("  PRED:", p[:90]); print("  REF :", r["target"][:90])
    return {"chrf": chrf, "bleu": bleu, "exact": exact, "preds": preds}


train = load_rows("data/interim/_tiny100_train.jsonl")
held = load_rows("data/interim/_tiny20_heldout.jsonl")
results = {}
base = AutoModelForSeq2SeqLM.from_pretrained("models/mt5-base", torch_dtype=torch.float32)
results["base_train"] = evaluate(base, train, "base/train100")
results["base_held"] = evaluate(base, held, "base/held20")
del base
base2 = AutoModelForSeq2SeqLM.from_pretrained("models/mt5-base", torch_dtype=torch.float32)
model = PeftModel.from_pretrained(base2, "checkpoints/tiny_gate1_cpu")
results["trained_train"] = evaluate(model, train, "trained/train100")
results["trained_held"] = evaluate(model, held, "trained/held20")
out = {k: {kk: vv for kk, vv in v.items() if kk != "preds"} for k, v in results.items()}
print(json.dumps(out, ensure_ascii=False, indent=2))
