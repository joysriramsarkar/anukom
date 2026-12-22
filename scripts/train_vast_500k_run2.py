#!/usr/bin/env python3
"""Continue Anukom SFT on 500k from the 500k-resume adapter (RTX 5060 Ti run).

Stops at MAX_STEPS or after TRAIN_TIME_LIMIT seconds (budget protection),
saves checkpoints every 500 steps and the final adapter at OUT.
No remote eval: adapter is downloaded and evaluated locally for free.
"""
import argparse
import json
import os
import time
from pathlib import Path

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import torch
from peft import PeftModel
from transformers import (
    AutoModelForSeq2SeqLM,
    T5Tokenizer,
    DataCollatorForSeq2Seq,
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
    TrainerCallback,
)

WORK = Path("/workspace")
DATA = WORK / "data" / "sft_500k_v1.jsonl"
MODEL = WORK / "models" / "mt5-base"
ADAPTER = WORK / "adapter500"
OUT = WORK / "output" / "anukom-sft-500k-run2"
CKPT = WORK / "ckpt_run2"
MAX_LEN = 256
MAX_STEPS = int(os.environ.get("MAX_STEPS", "9000"))
TRAIN_TIME_LIMIT = int(os.environ.get("TRAIN_TIME_LIMIT", "15300"))  # 4h15m wall clock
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
init_adapter = ADAPTER
if cli.resume and os.path.exists(os.path.join(cli.resume, "adapter_config.json")):
    init_adapter = Path(cli.resume)
print("init adapter:", init_adapter, flush=True)
model = PeftModel.from_pretrained(base, str(init_adapter), is_trainable=True)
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
print(f"tokenized {len(train_ds)} rows in {time.time() - t0:.1f}s", flush=True)
collator = DataCollatorForSeq2Seq(tok, model=model, label_pad_token_id=-100, pad_to_multiple_of=8)


class TimeLimitCallback(TrainerCallback):
    def __init__(self, limit_s):
        self.limit_s = limit_s
        self.t_start = time.time()

    def on_step_end(self, args, state, control, **kwargs):
        if time.time() - self.t_start >= self.limit_s:
            print(
                f"TIME LIMIT reached at step {state.global_step} "
                f"after {time.time() - self.t_start:.0f}s; stopping gracefully",
                flush=True,
            )
            control.should_training_stop = True
            control.should_save = True
        return control


args = Seq2SeqTrainingArguments(
    output_dir=str(CKPT),
    per_device_train_batch_size=8,
    gradient_accumulation_steps=4,
    learning_rate=2e-5,
    max_steps=MAX_STEPS,
    warmup_steps=100,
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
trainer = Seq2SeqTrainer(
    model=model,
    args=args,
    train_dataset=train_ds,
    data_collator=collator,
    callbacks=[TimeLimitCallback(TRAIN_TIME_LIMIT)],
)
trainer.train(resume_from_checkpoint=cli.resume)
model.save_pretrained(str(OUT))
tok.save_pretrained(str(OUT))
meta = {
    "steps": trainer.state.global_step,
    "elapsed_s": round(time.time() - t0, 1),
    "max_steps": MAX_STEPS,
    "time_limit_s": TRAIN_TIME_LIMIT,
    "lr": 2e-5,
}
(OUT / "run_info.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
(WORK / "TRAIN_RUN2_DONE").write_text(json.dumps(meta), encoding="utf-8")
print("TRAINING DONE", meta, flush=True)
