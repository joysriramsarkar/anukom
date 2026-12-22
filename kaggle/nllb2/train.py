"""Anukom research track — NLLB-200-distilled-600M + LoRA SFT (Kaggle T4).

NLLB is CC-BY-NC-4.0, so this adapter is research-only. The Apache-track student
stays mT5 (see kaggle/kernel/train.py).

Outputs (all under /kaggle/working):
  anukom-nllb-v1/     adapter + tokenizer
  metrics.json        FLORES devtest chrF++ / BLEU per language
  predictions.jsonl
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def _ensure(module: str, spec: str | None = None, want_version: str | None = None) -> None:
    try:
        mod = __import__(module)
        if want_version is None:
            return
        if str(getattr(mod, "__version__", "")).split("+")[0] == want_version:
            return
        print(f"{module} has version {getattr(mod, '__version__', '?')}, want {want_version}")
    except Exception:
        pass
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", spec or module])


def _drop_incompatible_torchao() -> None:
    try:
        from importlib.metadata import version

        v = version("torchao")
    except Exception:
        return
    try:
        major, minor = (int(x) for x in v.split(".")[:2])
    except ValueError:
        return
    if (major, minor) < (0, 16):
        print(f"removing incompatible torchao {v}")
        subprocess.check_call([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"])


_drop_incompatible_torchao()
_ensure("peft", "peft==0.22.0", want_version="0.22.0")
_ensure("sacrebleu", "sacrebleu")
_ensure("sentencepiece", "sentencepiece")

import sacrebleu
import torch
from peft import LoraConfig, get_peft_model
from transformers import (
    AutoModelForSeq2SeqLM,
    AutoTokenizer,
    DataCollatorForSeq2Seq,
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
    TrainerCallback,
)

MODEL = "facebook/nllb-200-distilled-600M"
SRC_CODE = {"en": "eng_Latn", "zh": "zho_Hans", "ja": "jpn_Jpan", "ko": "kor_Hang"}
TGT_CODE = "ben_Beng"
MAX_LEN = 192
STEPS = 800

WORK = Path("/kaggle/working")
WORK.mkdir(parents=True, exist_ok=True)
OUT = WORK / "anukom-nllb-v1"


def find_input() -> Path:
    root = Path("/kaggle/input")
    for p in [root / "anukom-data-v1", *sorted(x for x in root.glob("*") if x.is_dir())]:
        if (p / "train_100k.jsonl").exists():
            return p
    hits = list(root.rglob("train_100k.jsonl"))
    if hits:
        return hits[0].parent
    print("input dirs:", [p.name for p in root.iterdir()])
    raise FileNotFoundError("train_100k.jsonl not found under /kaggle/input")


INPUT = find_input()


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def looks_clean(r: dict) -> bool:
    """Drop pairs that cannot teach translation (empty, script-less, or extreme ratio)."""
    src = (r.get("source") or "").strip()
    tgt = (r.get("target") or "").strip()
    if len(src) < 8 or len(tgt) < 8:
        return False
    if not any(0x0980 <= ord(c) <= 0x09FF for c in tgt):
        return False
    ratio = len(tgt) / max(len(src), 1)
    lo, hi = (0.4, 2.5) if r.get("src_lang", "en") == "en" else (0.2, 6.0)
    return lo <= ratio <= hi


def make_training_args(**kwargs):
    import inspect

    allowed = set(inspect.signature(Seq2SeqTrainingArguments.__init__).parameters)
    dropped = sorted(k for k in kwargs if k not in allowed)
    if dropped:
        print("dropped unsupported training args:", dropped)
    return Seq2SeqTrainingArguments(**{k: v for k, v in kwargs.items() if k in allowed})


class PairDataset(torch.utils.data.Dataset):
    """NLLB needs the source language token on the encoder and on the labels."""

    def __init__(self, rows: list[dict], tok, max_len: int = MAX_LEN):
        self.items = []
        tgt_id = tok.convert_tokens_to_ids(TGT_CODE)
        for r in rows:
            code = SRC_CODE.get(r.get("src_lang", "en"), "eng_Latn")
            tok.src_lang = code
            enc = tok(r["source"], max_length=max_len, truncation=True)
            tok.src_lang = TGT_CODE
            tgt_ids = tok(r["target"], max_length=max_len, truncation=True)["input_ids"]
            # The leading target-language token duplicates decoder_start_token_id,
            # which already starts the decoder: strip it to avoid a double BOS.
            if tgt_ids and tgt_ids[0] == tgt_id:
                tgt_ids = tgt_ids[1:]
            enc["labels"] = tgt_ids
            self.items.append(enc)
        tok.src_lang = TGT_CODE

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, i: int) -> dict:
        return self.items[i]


class NaNGuard(TrainerCallback):
    def on_step_end(self, args, state, control, model=None, **kwargs):
        if model is None or state.global_step % 50 != 0:
            return
        for name, p in model.named_parameters():
            if p.requires_grad and torch.isnan(p).any():
                print(f"NaN detected at step {state.global_step}: {name}")
                control.should_training_stop = True
                return


def main() -> None:
    t0 = time.time()
    print("torch", torch.__version__, "cuda", torch.cuda.is_available())
    if torch.cuda.is_available():
        print("gpu", torch.cuda.get_device_name(0))

    train_rows = read_jsonl(INPUT / "train_100k.jsonl")
    kept = [r for r in train_rows if looks_clean(r)]
    print("train rows", len(train_rows), "-> clean", len(kept))
    train_rows = kept

    tok = AutoTokenizer.from_pretrained(MODEL, src_lang=SRC_CODE["en"])
    ben_id = tok.convert_tokens_to_ids(TGT_CODE)
    print("ben_Beng id", ben_id)

    model = AutoModelForSeq2SeqLM.from_pretrained(MODEL, torch_dtype=torch.float32)
    model.config.use_cache = False
    model.config.decoder_start_token_id = ben_id
    model.generation_config.decoder_start_token_id = ben_id
    model.generation_config.forced_bos_token_id = ben_id
    model.gradient_checkpointing_enable()

    model = get_peft_model(
        model,
        LoraConfig(
            r=32,
            lora_alpha=32,
            lora_dropout=0.05,
            target_modules=["q_proj", "k_proj", "v_proj", "out_proj", "fc1", "fc2"],
            bias="none",
            task_type="SEQ_2_SEQ_LM",
        ),
    )
    model.enable_input_require_grads()
    model.print_trainable_parameters()

    train_ds = PairDataset(train_rows, tok)
    collator = DataCollatorForSeq2Seq(
        tok, model=model, label_pad_token_id=-100, pad_to_multiple_of=8
    )

    args = make_training_args(
        output_dir=str(WORK / "ckpt"),
        per_device_train_batch_size=2,
        gradient_accumulation_steps=8,
        learning_rate=1e-4,
        max_steps=STEPS,
        warmup_steps=20,
        weight_decay=0.01,
        logging_steps=25,
        save_steps=100,
        save_total_limit=2,
        eval_strategy="no",
        predict_with_generate=True,
        generation_max_length=MAX_LEN,
        fp16=False,
        bf16=False,
        report_to="none",
        gradient_checkpointing=True,
        remove_unused_columns=False,
        dataloader_num_workers=2,
        lr_scheduler_type="cosine",
    )

    trainer = Seq2SeqTrainer(
        model=model,
        args=args,
        train_dataset=train_ds,
        data_collator=collator,
        processing_class=tok,
        callbacks=[NaNGuard()],
    )

    def find_resume() -> Path | None:
        root = WORK / "ckpt"
        if not root.exists():
            return None
        found = []
        for p in root.glob("checkpoint-*"):
            try:
                found.append((int(p.name.split("-")[-1]), p))
            except ValueError:
                continue
        if not found:
            return None
        step, path = max(found)
        if not (path / "trainer_state.json").exists():
            return None
        print(f"resume candidate: step {step} at {path}")
        return path

    resume = find_resume()
    if resume is not None:
        print("resuming from", resume)
        try:
            trainer.train(resume_from_checkpoint=str(resume))
        except Exception as exc:  # noqa: BLE001
            print("resume failed, starting fresh:", repr(exc))
            trainer.train()
    else:
        print("no checkpoint found, training from scratch")
        trainer.train()

    bad = [n for n, p in model.named_parameters() if p.requires_grad and torch.isnan(p).any()]
    if bad:
        raise RuntimeError(f"NaN adapter weights ({len(bad)} tensors); not saving. {bad[:5]}")
    trainer.save_model(str(OUT))
    tok.save_pretrained(str(OUT))
    print("saved", OUT)

    model.eval()
    # A leftover max_length in generation_config conflicts with max_new_tokens and
    # makes beam search return empty strings for many batches.
    model.generation_config.max_length = None
    metrics = {}
    preds_all = []
    for lang, code in SRC_CODE.items():
        path = INPUT / "eval" / f"flores_{lang}_200.jsonl"
        if not path.exists():
            continue
        rows = read_jsonl(path)
        preds = []
        for i in range(0, len(rows), 8):
            batch = rows[i : i + 8]
            tok.src_lang = code
            enc = tok(
                [r["source"] for r in batch],
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=MAX_LEN,
            ).to("cuda")
            with torch.inference_mode():
                gen = model.generate(
                    **enc,
                    forced_bos_token_id=ben_id,
                    max_new_tokens=MAX_LEN,
                    num_beams=4,
                )
            preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
        refs = [r["target"] for r in rows]
        chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
        bleu = sacrebleu.corpus_bleu(preds, [refs]).score
        metrics[lang] = {"n": len(rows), "chrF++": chrf, "BLEU": bleu}
        print(lang, metrics[lang])
        for r, p in zip(rows, preds):
            preds_all.append({**r, "pred": p})

    (WORK / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with (WORK / "predictions.jsonl").open("w", encoding="utf-8") as f:
        for r in preds_all:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("DONE", round(time.time() - t0, 1), "s", metrics)


if __name__ == "__main__":
    main()
