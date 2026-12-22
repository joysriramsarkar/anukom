#!/usr/bin/env python3
"""Continue Anukom SFT on the 500k dataset from the 100k-resume adapter.

Capped at MAX_STEPS so the run fits the remaining Vast.ai credit.
Saves checkpoints every 500 steps; safe to resume with --resume <ckpt>.
"""
import argparse
import json
import os
import time
from pathlib import Path

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import sacrebleu
import torch
from peft import PeftModel
from transformers import (
    AutoModelForSeq2SeqLM,
    T5Tokenizer,
    DataCollatorForSeq2Seq,
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
)

WORK = Path("/workspace")
DATA = WORK / "data" / "sft_500k_v1.jsonl"
MODEL = WORK / "models" / "mt5-base"
ADAPTER = WORK / "output" / "anukom-sft-100k-resume"
OUT = WORK / "output" / "anukom-sft-500k-resume"
CKPT = WORK / "ckpt500"
MAX_LEN = 256
MAX_STEPS = 10000
LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}

parser = argparse.ArgumentParser()
parser.add_argument("--resume", default=None)
cli = parser.parse_args()
t0 = time.time()


def read_jsonl(p):
    return [json.loads(line) for line in open(p, encoding="utf-8") if line.strip()]


rows = read_jsonl(DATA)
print(f"train rows: {len(rows)}", flush=True)

tok = T5Tokenizer.from_pretrained(str(MODEL))
base = AutoModelForSeq2SeqLM.from_pretrained(str(MODEL), torch_dtype=torch.float32)
base.config.use_cache = False
base.gradient_checkpointing_enable()
model = PeftModel.from_pretrained(base, str(ADAPTER), is_trainable=True)
model.enable_input_require_grads()
model.print_trainable_parameters()


class PairDataset(torch.utils.data.Dataset):
    def __init__(self, rows):
        self.items = []
        for row in rows:
            lang = row.get("src_lang", "en")
            src = f"translate {LANGS.get(lang, 'English')} to Bengali: " + row["source"]
            enc = tok(src, max_length=MAX_LEN, truncation=True)
            enc["labels"] = tok(row["target"], max_length=MAX_LEN, truncation=True)["input_ids"]
            self.items.append(enc)

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        return self.items[i]


train_ds = PairDataset(rows)
collator = DataCollatorForSeq2Seq(tok, model=model, label_pad_token_id=-100, pad_to_multiple_of=8)

args = Seq2SeqTrainingArguments(
    output_dir=str(CKPT),
    per_device_train_batch_size=8,
    gradient_accumulation_steps=4,
    learning_rate=2e-5,
    max_steps=MAX_STEPS,
    warmup_steps=200,
    weight_decay=0.01,
    logging_steps=100,
    save_steps=500,
    save_total_limit=4,
    eval_strategy="no",
    predict_with_generate=True,
    generation_max_length=MAX_LEN,
    fp16=False,
    bf16=False,
    report_to="none",
    gradient_checkpointing=True,
    remove_unused_columns=False,
    dataloader_num_workers=4,
    lr_scheduler_type="cosine",
    max_grad_norm=1.0,
)
trainer = Seq2SeqTrainer(model=model, args=args, train_dataset=train_ds, data_collator=collator)
trainer.train(resume_from_checkpoint=cli.resume)
model.save_pretrained(str(OUT))
tok.save_pretrained(str(OUT))
print("TRAINING DONE", round(time.time() - t0, 1), "s", flush=True)

model.eval()
metrics = {}
for lang in ["en", "zh", "ja", "ko"]:
    eval_rows = [json.loads(l) for l in open(f"/workspace/data/eval/flores200_{lang}_devtest.jsonl", encoding="utf-8") if l.strip()]
    preds = []
    for i in range(0, len(eval_rows), 8):
        texts = [f"translate {LANGS[lang]} to Bengali: " + r["source"] for r in eval_rows[i:i + 8]]
        enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=160).to("cuda")
        with torch.inference_mode():
            gen = model.generate(**enc, max_new_tokens=128, num_beams=2, no_repeat_ngram_size=3)
        preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
    refs = [r["target"] for r in eval_rows]
    chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
    bleu = sacrebleu.corpus_bleu(preds, [refs]).score
    metrics[lang] = {"n": len(eval_rows), "chrF++": chrf, "BLEU": bleu}
    print(f"{lang}: chrF++ {chrf:.2f} BLEU {bleu:.2f}", flush=True)

(OUT / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
(WORK / "TRAIN500K_DONE").write_text("done\n", encoding="utf-8")
print("ALL DONE", round(time.time() - t0, 1), "s", metrics, flush=True)
