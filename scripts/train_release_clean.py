#!/usr/bin/env python3
"""Train the release-track mT5-base LoRA adapter on license-clean data.

Starts from the base ``google/mt5-base`` checkpoint with a fresh LoRA adapter;
it must NOT initialise from the 500k research adapters (those were trained on
CC-BY-NC/unknown-provenance rows and are not redistributable).

Example (Vast RTX 5060 Ti, bf16):

    python scripts/train_release_clean.py \
        --data data/sft_release_clean_v1.jsonl \
        --dev-data data/sft_release_clean_v1.dev.jsonl \
        --model-dir models/mt5-base \
        --output-dir output/anukom-release-clean \
        --precision bf16 --max-steps 6000 --lang-weights en=0.5,ja=0.2,zh=0.2,ko=0.1

The default hyper-parameters mirror the safe run2 setup (LoRA r=32/alpha=64,
fp32, lr 2e-5, cosine, max_grad_norm 1.0, effective batch 32).
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import os
import time
from pathlib import Path

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import torch
from peft import LoraConfig, get_peft_model
from torch.utils.data import WeightedRandomSampler
from transformers import (
    AutoModelForSeq2SeqLM,
    DataCollatorForSeq2Seq,
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
    T5Tokenizer,
    TrainerCallback,
)

ROOT = Path(__file__).resolve().parents[1]
LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}
TARGET_MODULES = ["q", "k", "v", "o", "wi_0", "wi_1", "wo"]


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def parse_lang_weights(raw: str | None) -> dict[str, float] | None:
    if not raw:
        return None
    weights: dict[str, float] = {}
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        lang, value = part.split("=", 1)
        lang = lang.strip()
        if lang not in LANGS:
            raise SystemExit(f"unknown language in --lang-weights: {lang}")
        weights[lang] = float(value)
    if not weights:
        return None
    total = sum(weights.values())
    if total <= 0:
        raise SystemExit("--lang-weights must sum to a positive value")
    return {k: v / total for k, v in weights.items()}


class PairDataset(torch.utils.data.Dataset):
    def __init__(self, rows: list[dict], tok: T5Tokenizer, max_length: int):
        self.items: list[dict] = []
        self.langs: list[str] = []
        for row in rows:
            lang = str(row.get("src_lang", "en"))
            prompt = f"translate {LANGS.get(lang, 'English')} to Bengali: " + row["source"]
            enc = tok(prompt, max_length=max_length, truncation=True)
            enc["labels"] = tok(row["target"], max_length=max_length, truncation=True)["input_ids"]
            self.items.append(enc)
            self.langs.append(lang)

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, i: int) -> dict:
        return self.items[i]


class WeightedSeq2SeqTrainer(Seq2SeqTrainer):
    """Seq2SeqTrainer with an optional language-weighted sampler."""

    def __init__(self, *args, train_sampler=None, **kwargs):
        self._train_sampler = train_sampler
        super().__init__(*args, **kwargs)

    def _get_train_sampler(self, *args, **kwargs):
        if self._train_sampler is not None:
            return self._train_sampler
        return super()._get_train_sampler(*args, **kwargs)


class TimeLimitCallback(TrainerCallback):
    def __init__(self, limit_s: int):
        self.limit_s = limit_s
        self.t_start = time.time()

    def on_step_end(self, args, state, control, **kwargs):
        if self.limit_s > 0 and time.time() - self.t_start >= self.limit_s:
            print(
                f"TIME LIMIT reached at step {state.global_step} "
                f"after {time.time() - self.t_start:.0f}s; stopping gracefully",
                flush=True,
            )
            control.should_training_stop = True
            control.should_save = True
        return control


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "sft_release_clean_v1.jsonl")
    parser.add_argument(
        "--dev-data", type=Path, default=ROOT / "data" / "sft_release_clean_v1.dev.jsonl"
    )
    parser.add_argument("--model-dir", type=Path, default=ROOT / "models" / "mt5-base")
    parser.add_argument(
        "--output-dir", type=Path, default=ROOT / "kaggle" / "output-mt5-release-clean"
    )
    parser.add_argument("--checkpoint-dir", type=Path, default=None)
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--per-device-eval-batch-size", type=int, default=8)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--max-steps", type=int, default=6000)
    parser.add_argument("--warmup-steps", type=int, default=150)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--logging-steps", type=int, default=50)
    parser.add_argument("--save-steps", type=int, default=500)
    parser.add_argument("--save-total-limit", type=int, default=4)
    parser.add_argument("--eval-steps", type=int, default=500)
    parser.add_argument("--precision", choices=["fp32", "fp16", "bf16"], default="fp32")
    parser.add_argument("--lora-r", type=int, default=32)
    parser.add_argument("--lora-alpha", type=int, default=64)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dataloader-num-workers", type=int, default=2)
    parser.add_argument("--time-limit", type=int, default=0, help="wall-clock seconds; 0 = off")
    parser.add_argument(
        "--lang-weights",
        default=None,
        help="optional per-language sampling weights, e.g. en=0.5,ja=0.2,zh=0.2,ko=0.1",
    )
    parser.add_argument(
        "--resume-from-checkpoint", type=Path, default=None, help="Trainer checkpoint dir"
    )
    args = parser.parse_args()

    if not args.data.exists():
        raise SystemExit(f"missing training data: {args.data}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    ckpt_dir = args.checkpoint_dir or (args.output_dir / "checkpoints")
    ckpt_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    rows = read_jsonl(args.data)
    dev_rows = read_jsonl(args.dev_data) if args.dev_data and args.dev_data.exists() else []
    print(f"train rows: {len(rows)} | dev rows: {len(dev_rows)}", flush=True)
    print("train by lang:", dict(collections.Counter(r.get("src_lang", "?") for r in rows)), flush=True)
    print(
        "train by license:",
        dict(collections.Counter(r.get("license", "?") for r in rows)),
        flush=True,
    )

    tok = T5Tokenizer.from_pretrained(str(args.model_dir))
    dtype = {"fp32": torch.float32, "fp16": torch.float16, "bf16": torch.bfloat16}[args.precision]
    base = AutoModelForSeq2SeqLM.from_pretrained(str(args.model_dir), torch_dtype=dtype)
    base.config.use_cache = False
    base.gradient_checkpointing_enable()
    lora_config = LoraConfig(
        r=args.lora_r,
        lora_alpha=args.lora_alpha,
        lora_dropout=args.lora_dropout,
        target_modules=TARGET_MODULES,
        bias="none",
        task_type="SEQ_2_SEQ_LM",
    )
    model = get_peft_model(base, lora_config)
    model.enable_input_require_grads()
    model.print_trainable_parameters()

    train_ds = PairDataset(rows, tok, args.max_length)
    dev_ds = PairDataset(dev_rows, tok, args.max_length) if dev_rows else None
    print(f"tokenized in {time.time() - t0:.1f}s", flush=True)
    collator = DataCollatorForSeq2Seq(
        tok, model=model, label_pad_token_id=-100, pad_to_multiple_of=8
    )

    lang_weights = parse_lang_weights(args.lang_weights)
    sampler = None
    if lang_weights:
        counts = collections.Counter(train_ds.langs)
        weights = [
            lang_weights.get(lang, 0.0) / max(1, counts[lang]) for lang in train_ds.langs
        ]
        sampler = WeightedRandomSampler(weights, num_samples=len(train_ds), replacement=True)
        print("using weighted sampler:", lang_weights, "counts:", dict(counts), flush=True)

    training_args = Seq2SeqTrainingArguments(
        output_dir=str(ckpt_dir),
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.per_device_eval_batch_size,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        max_steps=args.max_steps,
        warmup_steps=args.warmup_steps,
        weight_decay=args.weight_decay,
        logging_steps=args.logging_steps,
        save_steps=args.save_steps,
        save_total_limit=args.save_total_limit,
        eval_strategy="steps" if (dev_ds is not None and args.eval_steps > 0) else "no",
        eval_steps=args.eval_steps if args.eval_steps > 0 else None,
        predict_with_generate=False,
        fp16=args.precision == "fp16",
        bf16=args.precision == "bf16",
        report_to="none",
        gradient_checkpointing=True,
        remove_unused_columns=False,
        dataloader_num_workers=args.dataloader_num_workers,
        lr_scheduler_type="cosine",
        max_grad_norm=1.0,
        seed=args.seed,
    )
    trainer = WeightedSeq2SeqTrainer(
        model=model,
        args=training_args,
        train_dataset=train_ds,
        eval_dataset=dev_ds,
        data_collator=collator,
        train_sampler=sampler,
        callbacks=[TimeLimitCallback(args.time_limit)],
    )
    resume = str(args.resume_from_checkpoint) if args.resume_from_checkpoint else None
    trainer.train(resume_from_checkpoint=resume)

    model.save_pretrained(str(args.output_dir))
    tok.save_pretrained(str(args.output_dir))
    meta = {
        "base_model": str(args.model_dir),
        "data": str(args.data),
        "dev_data": str(args.dev_data),
        "train_rows": len(rows),
        "dev_rows": len(dev_rows),
        "steps": trainer.state.global_step,
        "elapsed_s": round(time.time() - t0, 1),
        "max_steps": args.max_steps,
        "lr": args.lr,
        "precision": args.precision,
        "lora_r": args.lora_r,
        "lora_alpha": args.lora_alpha,
        "max_length": args.max_length,
        "effective_batch_size": args.batch_size * args.grad_accum,
        "lang_weights": lang_weights,
        "license": "Code/adapter CC0-1.0; base and combined weights Apache-2.0; data CC-BY-SA-4.0",
    }
    (args.output_dir / "run_info.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("TRAINING DONE", json.dumps(meta, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
