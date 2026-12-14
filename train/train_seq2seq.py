#!/usr/bin/env python3
"""Train an Anukom seq2seq student/teacher with HF Seq2SeqTrainer.

Examples:
  # CPU smoke test (1 step)
  python train/train_seq2seq.py --model models/mt5-base --family mt5 \
      --train data/interim/_smoke.jsonl --method lora --max-steps 1 \
      --batch 1 --out checkpoints/smoke

  # Student SFT on cloud GPU
  python train/train_seq2seq.py --model google/mt5-base --family mt5 \
      --train data/processed/research_v0_train.jsonl \
      --dev data/processed/research_v0_dev.jsonl \
      --method full --epochs 3 --batch 8 --grad-accum 8 --lr 2e-5 \
      --bf16 --out checkpoints/anukom-base-v1
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import torch
from transformers import (
    AutoModelForSeq2SeqLM,
    AutoTokenizer,
    DataCollatorForSeq2Seq,
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from anukom.config import lang_code

LANG_NAME = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}


def read_jsonl(path: Path, limit: int = 0) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
                if limit and len(rows) >= limit:
                    break
    return rows


class PairDataset(torch.utils.data.Dataset):
    def __init__(self, rows: list[dict], tok, family: str, max_length: int):
        self.rows = rows
        self.tok = tok
        self.family = family
        self.max_length = max_length

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, idx: int) -> dict:
        r = self.rows[idx]
        src_lang = r.get("src_lang", "en")
        src = r["source"]
        if self.family == "nllb":
            self.tok.src_lang = lang_code(src_lang, "nllb")
        elif self.family == "mt5":
            src = f"translate {LANG_NAME.get(src_lang, 'English')} to Bengali: " + src
        elif self.family == "madlad":
            src = "<2bn> " + src

        enc = self.tok(src, max_length=self.max_length, truncation=True)
        labels = self.tok(r["target"], max_length=self.max_length, truncation=True)["input_ids"]
        enc["labels"] = labels
        return enc


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--family", choices=["mt5", "nllb", "madlad"], default="mt5")
    ap.add_argument("--train", required=True)
    ap.add_argument("--dev", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--method", choices=["full", "lora", "qlora"], default="lora")
    ap.add_argument("--lora-r", type=int, default=64)
    ap.add_argument("--lora-alpha", type=int, default=128)
    ap.add_argument("--lora-dropout", type=float, default=0.05)
    ap.add_argument("--target-modules", default=None, help="comma-separated; defaults per family")
    ap.add_argument("--epochs", type=float, default=3)
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--grad-accum", type=int, default=16)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--max-length", type=int, default=256)
    ap.add_argument("--max-steps", type=int, default=-1)
    ap.add_argument("--warmup-ratio", type=float, default=0.03)
    ap.add_argument("--weight-decay", type=float, default=0.01)
    ap.add_argument("--label-smoothing", type=float, default=0.0)
    ap.add_argument("--eval-steps", type=int, default=500)
    ap.add_argument("--bf16", action="store_true")
    ap.add_argument("--gradient-checkpointing", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    train_rows = read_jsonl(ROOT / args.train, args.limit)
    dev_rows = read_jsonl(ROOT / args.dev) if args.dev else []
    print(f"train={len(train_rows):,} dev={len(dev_rows):,}")

    tok = AutoTokenizer.from_pretrained(args.model)
    model_kwargs = {"torch_dtype": torch.bfloat16 if args.bf16 and torch.cuda.is_available() else torch.float32}
    if args.method == "qlora":
        from transformers import BitsAndBytesConfig

        model_kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_compute_dtype=torch.bfloat16,
            bnb_4bit_quant_type="nf4",
        )
        model_kwargs["device_map"] = "auto"
    model = AutoModelForSeq2SeqLM.from_pretrained(args.model, **model_kwargs)

    if args.method in {"lora", "qlora"}:
        from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

        if args.method == "qlora":
            model = prepare_model_for_kbit_training(model)
        default_targets = {
            "mt5": ["q", "k", "v", "o", "wi_0", "wi_1", "wo"],
            "madlad": ["q", "k", "v", "o", "wi_0", "wi_1", "wo"],
            "nllb": ["q_proj", "k_proj", "v_proj", "out_proj", "fc1", "fc2"],
        }[args.family]
        targets = args.target_modules.split(",") if args.target_modules else default_targets
        model = get_peft_model(
            model,
            LoraConfig(
                r=args.lora_r,
                lora_alpha=args.lora_alpha,
                lora_dropout=args.lora_dropout,
                target_modules=targets,
                bias="none",
                task_type="SEQ_2_SEQ_LM",
            ),
        )
        # Required for gradient checkpointing with a frozen base: makes the
        # embedding outputs require grad so checkpointed segments get grad_fn.
        model.enable_input_require_grads()

    collator = DataCollatorForSeq2Seq(tok, model=model, label_pad_token_id=-100, pad_to_multiple_of=8)
    train_ds = PairDataset(train_rows, tok, args.family, args.max_length)
    dev_ds = PairDataset(dev_rows, tok, args.family, args.max_length) if dev_rows else None

    training_args = Seq2SeqTrainingArguments(
        output_dir=str(ROOT / args.out),
        per_device_train_batch_size=args.batch,
        per_device_eval_batch_size=args.batch,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        num_train_epochs=args.epochs,
        max_steps=args.max_steps,
        warmup_ratio=args.warmup_ratio,
        weight_decay=args.weight_decay,
        label_smoothing_factor=args.label_smoothing,
        logging_steps=10,
        save_strategy="steps",
        save_steps=args.eval_steps,
        load_best_model_at_end=bool(dev_ds),
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        save_total_limit=3,
        eval_strategy="steps" if dev_ds else "no",
        eval_steps=args.eval_steps if dev_ds else None,
        predict_with_generate=True,
        generation_max_length=args.max_length,
        bf16=args.bf16 and torch.cuda.is_available(),
        fp16=False,
        report_to="none",
        gradient_checkpointing=args.gradient_checkpointing,
        remove_unused_columns=False,
    )

    trainer = Seq2SeqTrainer(
        model=model,
        args=training_args,
        train_dataset=train_ds,
        eval_dataset=dev_ds,
        data_collator=collator,
        processing_class=tok,
    )
    trainer.train()
    trainer.save_model(str(ROOT / args.out))
    tok.save_pretrained(str(ROOT / args.out))
    print(f"saved -> {ROOT / args.out}")


if __name__ == "__main__":
    main()
