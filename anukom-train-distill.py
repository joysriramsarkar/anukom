"""Anukom Kaggle SFT — mT5-base + LoRA on a 100k balanced subset.

Runs as a Kaggle script kernel (GPU T4). Outputs:
  /kaggle/working/anukom-base-v1/   (adapter + tokenizer)
  /kaggle/working/metrics.json
  /kaggle/working/predictions.jsonl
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
    """Install ``spec`` when the module is missing or the wrong version."""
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
    """Kaggle ships torchao 0.10, which peft refuses to work with (hard ImportError)."""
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

INPUT = Path("/kaggle/input/anukom-data-v1")


def find_input() -> Path:
    """Kaggle mounts datasets under /kaggle/input/<slug>; find the file robustly."""
    candidates = [INPUT]
    candidates += sorted(p for p in Path("/kaggle/input").glob("*") if p.is_dir())
    for p in candidates:
        if (p / "madlad_synth_bn_clean.jsonl").exists():
            return p
    hits = list(Path("/kaggle/input").rglob("madlad_synth_bn_clean.jsonl"))
    if hits:
        return hits[0].parent
    print("input dirs:", [p.name for p in Path("/kaggle/input").iterdir()])
    raise FileNotFoundError("madlad_synth_bn_clean.jsonl not found under /kaggle/input")


INPUT = find_input()
print("using input:", INPUT)
WORK = Path("/kaggle/working")
WORK.mkdir(parents=True, exist_ok=True)
OUT = WORK / "anukom-distill-v1"
MAX_LEN = 256
LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def make_training_args(**kwargs):
    """Drop arguments not supported by the installed transformers version."""
    import inspect

    allowed = set(inspect.signature(Seq2SeqTrainingArguments.__init__).parameters)
    dropped = {k: v for k, v in kwargs.items() if k not in allowed}
    if dropped:
        print("dropped unsupported training args:", sorted(dropped))
    return Seq2SeqTrainingArguments(**{k: v for k, v in kwargs.items() if k in allowed})


class PairDataset(torch.utils.data.Dataset):
    def __init__(self, rows: list[dict], tok, max_len: int = MAX_LEN):
        self.items = []
        for r in rows:
            lang = r.get("src_lang", "en")
            src = f"translate {LANGS.get(lang, 'English')} to Bengali: " + r["source"]
            enc = tok(src, max_length=max_len, truncation=True)
            labels = tok(r["target"], max_length=max_len, truncation=True)["input_ids"]
            enc["labels"] = labels
            self.items.append(enc)

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, i: int) -> dict:
        return self.items[i]


class NaNGuard(TrainerCallback):
    """Stop before a NaN adapter is saved."""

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

    train_rows = read_jsonl(INPUT / "madlad_synth_bn_clean.jsonl")
    print("train rows", len(train_rows))

    tok = AutoTokenizer.from_pretrained("google/mt5-base")
    model = AutoModelForSeq2SeqLM.from_pretrained("google/mt5-base", torch_dtype=torch.float32)
    model.config.use_cache = False
    model.gradient_checkpointing_enable()

    model = get_peft_model(
        model,
        LoraConfig(
            r=32,
            lora_alpha=64,
            lora_dropout=0.05,
            target_modules=["q", "k", "v", "o", "wi_0", "wi_1", "wo"],
            bias="none",
            task_type="SEQ_2_SEQ_LM",
        ),
    )
    model.enable_input_require_grads()
    model.print_trainable_parameters()

    train_ds = PairDataset(train_rows, tok)
    collator = DataCollatorForSeq2Seq(tok, model=model, label_pad_token_id=-100, pad_to_multiple_of=8)

    args = make_training_args(
        output_dir=str(WORK / "ckpt"),
        per_device_train_batch_size=1,
        gradient_accumulation_steps=16,
        learning_rate=3e-5,
        num_train_epochs=1,
        max_steps=1500,
        warmup_steps=100,
        weight_decay=0.01,
        logging_steps=25,
        save_steps=100,
        save_total_limit=2,
        eval_strategy="no",
        predict_with_generate=True,
        generation_max_length=MAX_LEN,
        fp16=True,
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
        """Resume from the newest checkpoint, first in working then in attached datasets.

        Handles both layouts: checkpoint files in a checkpoint-* subdirectory, or
        stored flat at a dataset root (trainer_state.json at the root). The step is
        read from trainer_state.json so flat layouts work too.
        """
        roots = [WORK / "ckpt", Path("/kaggle/input")]
        found: list[tuple[int, Path]] = []
        for root in roots:
            if not root.exists():
                continue
            for state_path in root.rglob("trainer_state.json"):
                path = state_path.parent
                try:
                    step = int(json.loads(state_path.read_text(encoding="utf-8")).get("global_step", 0))
                except Exception:
                    continue
                found.append((step, path))
        if not found:
            return None
        step, path = max(found)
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
    metrics = {}
    preds_all = []
    eval_dir = INPUT / "eval"
    if not eval_dir.exists() and (INPUT / "eval.zip").exists():
        import zipfile

        eval_dir = WORK / "eval"
        with zipfile.ZipFile(INPUT / "eval.zip") as zf:
            zf.extractall(eval_dir)
        print("extracted eval.zip ->", eval_dir)
    for lang in ("en", "zh", "ja", "ko"):
        path = eval_dir / f"flores_{lang}_200.jsonl"
        if not path.exists():
            continue
        rows = read_jsonl(path)
        preds = []
        for i in range(0, len(rows), 4):
            batch = rows[i : i + 4]
            texts = [f"translate {LANGS[lang]} to Bengali: " + r["source"] for r in batch]
            enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=MAX_LEN).to("cuda")
            with torch.inference_mode():
                gen = model.generate(
                    **enc, max_new_tokens=MAX_LEN, num_beams=2,
                    no_repeat_ngram_size=3,
                )
            preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
        refs = [r["target"] for r in rows]
        chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
        bleu = sacrebleu.corpus_bleu(preds, [refs]).score
        metrics[lang] = {"n": len(rows), "chrF++": chrf, "BLEU": bleu}
        print(lang, metrics[lang])
        for r, p in zip(rows, preds):
            preds_all.append({**r, "pred": p})

    (WORK / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    with (WORK / "predictions.jsonl").open("w", encoding="utf-8") as f:
        for r in preds_all:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("DONE", round(time.time() - t0, 1), "s", metrics)


if __name__ == "__main__":
    main()
