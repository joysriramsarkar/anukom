"""Anukom Kaggle SFT v4 — mT5-base + LoRA on the CLEANED balanced mix.

Input : /kaggle/input/.../train_release_clean_mix.jsonl  (171k rows; clean 538k
        mix en-capped to 110k + full cleaned CJK + curated bn-ja sentences,
        13-gram decontaminated against FLORES/IN22/bn-ja eval)
Output: /kaggle/working/anukom-clean-v1/  (adapter + tokenizer)
        /kaggle/working/metrics.json      (FLORES 200/lang chrF++/BLEU)
        /kaggle/working/predictions.jsonl
        /kaggle/working/monitor.jsonl     (small dev eval every 500 steps)

Changes vs the balanced run (v3):
  - Track-A release-tier data only (release_v1_train_clean; no NC/unknown tiers)
  - cleaned data instead of unfiltered (no mined-mismatch/garble rows)
  - per-device batch 8 x grad_accum 2 (was 1 x 16) for T4 throughput
  - effective adapter LR 3e-4 (arg 1.5e-4, alpha/r=2) — local LR sweep showed
    effective 3e-4 learns, 1e-4 barely; v1/v2 used effective 1e-4
  - time-budget callback stops cleanly before the 12h Kaggle session limit
  - mid-run small dev eval (64 sents, greedy) logged to monitor.jsonl
  - OOM fallback: retries with batch 4 x accum 4
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

T_START = time.time()
TRAIN_BUDGET_S = 11 * 3600 - 300  # stop training at ~10.9h; eval+save need the rest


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

WORK = Path("/kaggle/working")
WORK.mkdir(parents=True, exist_ok=True)
OUT = WORK / "anukom-clean-large-v1"
MAX_LEN = 192
LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}


def find_input() -> Path:
    hits = list(Path("/kaggle/input").rglob("train_release_clean_mix.jsonl"))
    if hits:
        return hits[0].parent
    print("input dirs:", [p.name for p in Path("/kaggle/input").iterdir()])
    raise FileNotFoundError("train_release_clean_mix.jsonl not found under /kaggle/input")


INPUT = find_input()
print("using input:", INPUT, flush=True)

EVAL_DIR = INPUT / "eval"
if not EVAL_DIR.exists() and (INPUT / "eval.zip").exists():
    import zipfile

    EVAL_DIR = WORK / "eval"
    with zipfile.ZipFile(INPUT / "eval.zip") as zf:
        zf.extractall(EVAL_DIR)
    print("extracted eval.zip ->", EVAL_DIR, flush=True)


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def make_training_args(**kwargs):
    import inspect

    allowed = set(inspect.signature(Seq2SeqTrainingArguments.__init__).parameters)
    dropped = {k: v for k, v in kwargs.items() if k not in allowed}
    if dropped:
        print("dropped unsupported training args:", sorted(dropped))
    return Seq2SeqTrainingArguments(**{k: v for k, v in kwargs.items() if k in allowed})


class PairDataset(torch.utils.data.Dataset):
    """Lazy tokenization — keeps RAM low for 171k rows."""

    def __init__(self, rows: list[dict], tok, max_len: int = MAX_LEN):
        self.rows = rows
        self.tok = tok
        self.max_len = max_len

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, i: int) -> dict:
        r = self.rows[i]
        lang = r.get("src_lang", "en")
        src = f"translate {LANGS.get(lang, 'English')} to Bengali: " + r["source"]
        enc = self.tok(src, max_length=self.max_len, truncation=True)
        enc["labels"] = self.tok(r["target"], max_length=self.max_len, truncation=True)["input_ids"]
        return enc


class NaNGuard(TrainerCallback):
    def on_step_end(self, args, state, control, model=None, **kwargs):
        if model is None or state.global_step % 50 != 0:
            return
        for name, p in model.named_parameters():
            if p.requires_grad and torch.isnan(p).any():
                print(f"NaN detected at step {state.global_step}: {name}", flush=True)
                control.should_training_stop = True
                return


class TimeLimit(TrainerCallback):
    def on_step_end(self, args, state, control, **kwargs):
        if time.time() - T_START > TRAIN_BUDGET_S:
            print(f"time budget reached at step {state.global_step}", flush=True)
            control.should_training_stop = True


class SmallDevEval(TrainerCallback):
    """Greedy chrF++ on 32 en + 32 ja FLORES sentences every `every` steps."""

    def __init__(self, eval_rows: list[dict], tok, every: int = 500):
        self.rows = eval_rows
        self.tok = tok
        self.every = every
        self.log_path = WORK / "monitor.jsonl"

    def on_step_end(self, args, state, control, model=None, **kwargs):
        if model is None or state.global_step % self.every != 0:
            return
        try:
            was_training = model.training
            model.eval()
            old_cache = model.config.use_cache
            model.config.use_cache = True
            preds, refs = [], []
            with torch.inference_mode():
                for i in range(0, len(self.rows), 8):
                    batch = self.rows[i : i + 8]
                    texts = [
                        f"translate {LANGS[r['src_lang']]} to Bengali: " + r["source"]
                        for r in batch
                    ]
                    enc = self.tok(
                        texts, return_tensors="pt", padding=True, truncation=True, max_length=MAX_LEN
                    ).to(model.device)
                    gen = model.generate(**enc, max_new_tokens=128, num_beams=1)
                    preds.extend(self.tok.batch_decode(gen, skip_special_tokens=True))
                    refs.extend(r["target"] for r in batch)
            score = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
            rec = {"step": state.global_step, "chrf_dev64": round(score, 3)}
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
            print("MONITOR", rec, flush=True)
            model.config.use_cache = old_cache
            if was_training:
                model.train()
        except Exception as exc:  # noqa: BLE001
            print("monitor eval failed:", repr(exc), flush=True)
            try:
                model.train()
            except Exception:
                pass


def find_resume() -> Path | None:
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


def main() -> None:
    print("torch", torch.__version__, "cuda", torch.cuda.is_available(), flush=True)
    if torch.cuda.is_available():
        print("gpu", torch.cuda.get_device_name(0), flush=True)

    train_rows = read_jsonl(INPUT / "train_release_clean_mix.jsonl")
    print("train rows", len(train_rows), flush=True)

    # Small dev monitoring set: 32 en + 32 ja from FLORES 200
    dev_rows: list[dict] = []
    for lang in ("en", "ja"):
        p = EVAL_DIR / f"flores_{lang}_200.jsonl"
        if p.exists():
            dev_rows.extend(read_jsonl(p)[:32])
    if not dev_rows:
        dev_rows = train_rows[-64:]
        print("no FLORES eval found; using last 64 train rows as dev", flush=True)

    tok = AutoTokenizer.from_pretrained("google/mt5-large")
    model = AutoModelForSeq2SeqLM.from_pretrained("google/mt5-large", torch_dtype=torch.float32)
    model.config.use_cache = False
    model.gradient_checkpointing_enable()

    model = get_peft_model(
        model,
        LoraConfig(
            r=16,
            lora_alpha=32,
            lora_dropout=0.05,
            target_modules=["q", "k", "v", "o", "wi_0", "wi_1", "wo"],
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

    def build_args(batch: int, accum: int):
        return make_training_args(
            output_dir=str(WORK / "ckpt"),
            per_device_train_batch_size=batch,
            gradient_accumulation_steps=accum,
            learning_rate=1.5e-4,
            num_train_epochs=1,
            max_steps=1800,
            warmup_steps=300,
            weight_decay=0.01,
            logging_steps=25,
            save_steps=250,
            save_total_limit=2,
            eval_strategy="no",
            fp16=True,
            bf16=False,
            report_to="none",
            gradient_checkpointing=True,
            remove_unused_columns=False,
            dataloader_num_workers=2,
            lr_scheduler_type="cosine",
        )

    callbacks = [NaNGuard(), TimeLimit()]
    if dev_rows:
        callbacks.append(SmallDevEval(dev_rows, tok, every=500))

    trainer = None
    for batch, accum in ((2, 8), (1, 16)):
        args = build_args(batch, accum)
        trainer = Seq2SeqTrainer(
            model=model,
            args=args,
            train_dataset=train_ds,
            data_collator=collator,
            processing_class=tok,
            callbacks=callbacks,
        )
        try:
            resume = find_resume()
            if resume is not None:
                print("resuming from", resume, flush=True)
                try:
                    trainer.train(resume_from_checkpoint=str(resume))
                except Exception as exc:  # noqa: BLE001
                    if "out of memory" in str(exc).lower():
                        raise
                    print("resume failed, starting fresh:", repr(exc), flush=True)
                    trainer.train()
            else:
                print(f"training from scratch (batch={batch}, accum={accum})", flush=True)
                trainer.train()
            break
        except RuntimeError as exc:
            if "out of memory" in str(exc).lower():
                print(f"OOM with batch={batch} accum={accum}; trying smaller batch", flush=True)
                torch.cuda.empty_cache()
                continue
            raise

    bad = [n for n, p in model.named_parameters() if p.requires_grad and torch.isnan(p).any()]
    if bad:
        raise RuntimeError(f"NaN adapter weights ({len(bad)} tensors); not saving. {bad[:5]}")
    trainer.save_model(str(OUT))
    tok.save_pretrained(str(OUT))
    print("saved", OUT, flush=True)

    model.eval()
    metrics = {}
    preds_all = []
    eval_dir = EVAL_DIR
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
                    **enc, max_new_tokens=MAX_LEN, num_beams=2, no_repeat_ngram_size=3
                )
            preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
        refs = [r["target"] for r in rows]
        chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
        bleu = sacrebleu.corpus_bleu(preds, [refs]).score
        metrics[lang] = {"n": len(rows), "chrF++": chrf, "BLEU": bleu}
        print(lang, metrics[lang], flush=True)
        for r, p in zip(rows, preds):
            preds_all.append({**r, "pred": p})

    if not metrics and dev_rows:
        # No FLORES eval on the dataset: score the internal dev split instead
        # so metrics.json is never empty.
        preds = []
        for i in range(0, len(dev_rows), 4):
            batch = dev_rows[i : i + 4]
            texts = [
                f"translate {LANGS.get(r.get('src_lang', 'en'), 'English')} to Bengali: " + r["source"]
                for r in batch
            ]
            enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=MAX_LEN).to("cuda")
            with torch.inference_mode():
                gen = model.generate(**enc, max_new_tokens=MAX_LEN, num_beams=2, no_repeat_ngram_size=3)
            preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
        refs = [r["target"] for r in dev_rows]
        metrics["dev_fallback"] = {
            "n": len(dev_rows),
            "chrF++": sacrebleu.corpus_chrf(preds, [refs], word_order=2).score,
            "BLEU": sacrebleu.corpus_bleu(preds, [refs]).score,
        }
        print("dev_fallback", metrics["dev_fallback"], flush=True)
        for r, p in zip(dev_rows, preds):
            preds_all.append({**r, "pred": p})

    (WORK / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    with (WORK / "predictions.jsonl").open("w", encoding="utf-8") as f:
        for r in preds_all:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("DONE", round(time.time() - T_START, 1), "s", metrics, flush=True)


if __name__ == "__main__":
    main()
