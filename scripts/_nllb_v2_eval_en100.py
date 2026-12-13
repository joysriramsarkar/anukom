"""Trustworthy CPU eval for NLLB v2 adapter: en-100, beam 4, max_new_tokens=128."""

import json
import time

import sacrebleu
import torch
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

torch.set_num_threads(8)

MODEL = "facebook/nllb-200-distilled-600M"
ADAPTER = "kaggle/output-nllb2/ckpt/checkpoint-300"
N = 100
MAX_NEW = 128

rows = [json.loads(l) for l in open("kaggle/output-nllb2/predictions.jsonl", encoding="utf-8")]
en = [r for r in rows if r["src_lang"] == "en"][:N]
srcs = [r["source"] for r in en]
refs = [r["target"] for r in en]

tok = AutoTokenizer.from_pretrained(MODEL)
ben_id = tok.convert_tokens_to_ids("ben_Beng")
model = AutoModelForSeq2SeqLM.from_pretrained(MODEL, torch_dtype=torch.float32).eval()
model.generation_config.max_length = None


def translate(m, batch=4):
    out = []
    tok.src_lang = "eng_Latn"
    t0 = time.time()
    for i in range(0, len(srcs), batch):
        chunk = srcs[i : i + batch]
        enc = tok(chunk, return_tensors="pt", padding=True, truncation=True, max_length=192)
        with torch.inference_mode():
            gen = m.generate(
                **enc,
                forced_bos_token_id=ben_id,
                max_new_tokens=MAX_NEW,
                num_beams=4,
            )
        out.extend(tok.batch_decode(gen, skip_special_tokens=True))
        print(f"  {i + len(chunk)}/{len(srcs)} ({time.time() - t0:.0f}s)", flush=True)
    return out


def score(preds, tag):
    empty = sum(1 for p in preds if not p.strip())
    chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
    bleu = sacrebleu.corpus_bleu(preds, [refs]).score
    print(f"{tag}: chrF++ {chrf:.2f}  BLEU {bleu:.2f}  empty {empty}/{len(preds)}", flush=True)
    for p in preds[:2]:
        print("   ", repr(p[:100]), flush=True)


print(f"n={len(srcs)}", flush=True)
zs = translate(model)
score(zs, "zero-shot")
del model

base = AutoModelForSeq2SeqLM.from_pretrained(MODEL, torch_dtype=torch.float32)
lora = PeftModel.from_pretrained(base, ADAPTER).eval()
lora.generation_config.max_length = None
preds = translate(lora)
score(preds, "lora-v2")
with open("reports/nllb_v2_local_eval_en100.jsonl", "w", encoding="utf-8") as f:
    for r, p in zip(en, preds):
        f.write(json.dumps({**r, "pred_lora_v2": p}, ensure_ascii=False) + "\n")
print("done", flush=True)
