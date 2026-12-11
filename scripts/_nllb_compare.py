"""Compare NLLB zero-shot vs the LoRA adapter on the same sentences (CPU)."""

import time

import torch
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

torch.set_num_threads(8)

MODEL = "facebook/nllb-200-distilled-600M"
ADAPTER = "kaggle/output-nllb/anukom-nllb-v1"
BEN = "ben_Beng"

SENTS = [
    ("eng_Latn", '"We now have 4-month-old mice that are non-diabetic that used to be diabetic," he added.'),
    ("eng_Latn", "The government announced new measures to address the economic crisis."),
    ("zho_Hans", "这是一个测试句子。"),
]

tok = AutoTokenizer.from_pretrained(MODEL)
ben_id = tok.convert_tokens_to_ids(BEN)
base = AutoModelForSeq2SeqLM.from_pretrained(MODEL, torch_dtype=torch.float32).eval()


def run(model, tag):
    for code, text in SENTS:
        tok.src_lang = code
        enc = tok(text, return_tensors="pt", truncation=True, max_length=192)
        t0 = time.time()
        with torch.inference_mode():
            gen = model.generate(
                **enc,
                forced_bos_token_id=ben_id,
                max_new_tokens=96,
                num_beams=2,
            )
        out = tok.decode(gen[0], skip_special_tokens=True)
        print(f"[{tag}] {code} ({time.time()-t0:.0f}s): {out[:120]!r}")


run(base, "zero-shot")
lora = PeftModel.from_pretrained(base, ADAPTER).eval()
run(lora, "lora")
