"""Anukom release-clean Kaggle SFT — mT5-base + fresh LoRA on audited data.

Input : /kaggle/input/joysriramsarkar/anukom-data-release-clean/
        sft_release_clean_v1.jsonl      (151,057 train rows, NFC)
        sft_release_clean_v1.dev.jsonl  (3,083 dev rows)
        eval.zip / eval/flores_*_200.jsonl
Output: /kaggle/working/anukom-release-clean/  (adapter + tokenizer)
        /kaggle/working/metrics.json           (FLORES 200/lang chrF++/BLEU)
        /kaggle/working/predictions.jsonl
        /kaggle/working/run_info.json

The audited split is prebuilt by ``scripts/prepare_sft_release_clean.py`` and
only contains Anuvaad + ALT (CC-BY-4.0) and WikiMatrix (CC-BY-SA-4.0) rows.
This script hard-fails on any other license or decomposed nukta, then trains a
fresh LoRA adapter from google/mt5-base. It never loads a 500k research adapter.
"""

from __future__ import annotations

import collections
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import zipfile
from pathlib import Path

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
T_START = time.time()


def _ensure(module: str, spec: str | None = None, want_version: str | None = None) -> None:
    try:
        mod = __import__(module)
        if want_version is None:
            return
        if str(getattr(mod, "__version__", "")).split("+")[0] == want_version:
            return
    except Exception:
        pass
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", spec or module])


def _drop_incompatible_torchao() -> None:
    try:
        from importlib.metadata import version

        v = version("torchao")
        major, minor = (int(x) for x in v.split(".")[:2])
    except Exception:
        return
    if (major, minor) < (0, 16):
        print(f"removing incompatible torchao {v}", flush=True)
        subprocess.check_call([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"])


_drop_incompatible_torchao()
_ensure("peft", "peft==0.22.0", want_version="0.22.0")
_ensure("sacrebleu", "sacrebleu")
_ensure("sentencepiece", "sentencepiece")

import sacrebleu
import torch
from peft import LoraConfig, get_peft_model
from torch.utils.data import WeightedRandomSampler
from transformers import (
    AutoModelForSeq2SeqLM,
    AutoTokenizer,
    DataCollatorForSeq2Seq,
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
    TrainerCallback,
)

INPUT_ROOT = Path(os.getenv("ANUKOM_INPUT_DIR", "/kaggle/input"))
WORK = Path(os.getenv("ANUKOM_WORK_DIR", "/kaggle/working"))
WORK.mkdir(parents=True, exist_ok=True)
OUT = WORK / "anukom-release-clean"
MAX_LEN = int(os.getenv("ANUKOM_MAX_LEN", "256"))
MAX_STEPS = int(os.getenv("ANUKOM_MAX_STEPS", "6000"))
PRECISION = os.getenv("ANUKOM_PRECISION", "fp32")
MODEL_DIR = os.getenv("ANUKOM_MODEL_DIR", "google/mt5-base")
TRAIN_BUDGET_S = int(os.getenv("ANUKOM_TIME_LIMIT", str(10 * 3600 + 45 * 60)))
LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}
LANG_WEIGHTS = {"en": 0.5, "ja": 0.2, "zh": 0.2, "ko": 0.1}
WS_RE = re.compile(r"\s+")


def normalize(text: object) -> str:
    t = unicodedata.normalize("NFC", str(text or "")).strip()
    t = (
        t.replace("\u09a1\u09bc", "\u09dc")
        .replace("\u09a2\u09bc", "\u09dd")
        .replace("\u09af\u09bc", "\u09df")
    )
    return WS_RE.sub(" ", t)


def find_input() -> Path:
    if INPUT_ROOT.exists():
        hits = list(INPUT_ROOT.rglob("sft_release_clean_v1.jsonl"))
        if hits:
            return hits[0].parent
    raise FileNotFoundError("sft_release_clean_v1.jsonl not found under input")


INPUT = find_input()
print("using input:", INPUT, flush=True)

EVAL_DIR = INPUT / "eval"
if not EVAL_DIR.exists() and (INPUT / "eval.zip").exists():
    EVAL_DIR = WORK / "eval"
    with zipfile.ZipFile(INPUT / "eval.zip") as zf:
        zf.extractall(EVAL_DIR)
    print("extracted eval.zip ->", EVAL_DIR, flush=True)


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


ALLOWED_LICENSES = {"CC-BY-4.0", "CC-BY-SA-4.0"}


def validate_release_rows(rows: list[dict], split: str) -> None:
    """Hard-fail if any row is not from the audited release licenses."""
    if not rows:
        raise RuntimeError(f"release {split} split is empty")
    bad = sorted({str(r.get("license", "") or "<missing>") for r in rows} - ALLOWED_LICENSES)
    if bad:
        raise RuntimeError(f"release {split} contains non-vetted licenses: {bad}")
    for i, row in enumerate(rows):
        for field in ("source", "target"):
            text = str(row.get(field, ""))
            if "\u09af\u09bc" in text or "\u09a1\u09bc" in text or "\u09a2\u09bc" in text:
                raise RuntimeError(f"decomposed Bengali nukta in {split}[{i}].{field}")
    print(
        f"release {split} OK: {len(rows)} rows, "
        f"licenses={dict(collections.Counter(r.get('license') for r in rows))}",
        flush=True,
    )


def build_split() -> tuple[list[dict], list[dict]]:
    """Load the audited prebuilt split generated by the repo script."""
    train_path = INPUT / "sft_release_clean_v1.jsonl"
    dev_path = INPUT / "sft_release_clean_v1.dev.jsonl"
    if not train_path.exists() or not dev_path.exists():
        raise FileNotFoundError(
            "dataset version must provide sft_release_clean_v1.jsonl and "
            "sft_release_clean_v1.dev.jsonl"
        )
    print("using prebuilt audited split", flush=True)
    train = read_jsonl(train_path)
    dev = read_jsonl(dev_path)
    validate_release_rows(train, "train")
    validate_release_rows(dev, "dev")
    return train, dev


class PairDataset(torch.utils.data.Dataset):
    def __init__(self, rows: list[dict], tok, max_len: int):
        self.rows = rows
        self.tok = tok
        self.max_len = max_len
        self.langs = [r.get("src_lang", "en") for r in rows]

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, i: int) -> dict:
        r = self.rows[i]
        lang = r.get("src_lang", "en")
        src = f"translate {LANGS.get(lang, 'English')} to Bengali: " + r["source"]
        enc = self.tok(src, max_length=self.max_len, truncation=True)
        enc["labels"] = self.tok(r["target"], max_length=self.max_len, truncation=True)["input_ids"]
        return enc


class WeightedSeq2SeqTrainer(Seq2SeqTrainer):
    def __init__(self, *args, train_sampler=None, **kwargs):
        self._train_sampler = train_sampler
        super().__init__(*args, **kwargs)

    def _get_train_sampler(self, *args, **kwargs):
        if self._train_sampler is not None:
            return self._train_sampler
        return super()._get_train_sampler(*args, **kwargs)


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


def make_training_args(**kwargs):
    import inspect

    allowed = set(inspect.signature(Seq2SeqTrainingArguments.__init__).parameters)
    dropped = {k: v for k, v in kwargs.items() if k not in allowed}
    if dropped:
        print("dropped unsupported training args:", sorted(dropped), flush=True)
    return Seq2SeqTrainingArguments(**{k: v for k, v in kwargs.items() if k in allowed})


def find_resume() -> Path | None:
    """Only look in this session's working dir; never resume a research adapter."""
    root = WORK / "ckpt"
    found: list[tuple[int, Path]] = []
    if root.exists():
        for state_path in root.rglob("trainer_state.json"):
            try:
                step = int(json.loads(state_path.read_text(encoding="utf-8")).get("global_step", 0))
            except Exception:
                continue
            found.append((step, state_path.parent))
    if not found:
        return None
    step, path = max(found)
    print(f"resume candidate: step {step} at {path}", flush=True)
    return path


def evaluate(model, tok, eval_dir: Path) -> tuple[dict, list[dict]]:
    model.eval()
    metrics: dict = {}
    preds_all: list[dict] = []
    for lang in ("en", "zh", "ja", "ko"):
        path = eval_dir / f"flores_{lang}_200.jsonl"
        if not path.exists():
            continue
        rows = read_jsonl(path)
        preds: list[str] = []
        for i in range(0, len(rows), 4):
            batch = rows[i : i + 4]
            texts = [f"translate {LANGS[lang]} to Bengali: " + r["source"] for r in batch]
            enc = tok(
                texts, return_tensors="pt", padding=True, truncation=True, max_length=MAX_LEN
            ).to(model.device)
            with torch.inference_mode():
                gen = model.generate(
                    **enc, max_new_tokens=MAX_LEN, num_beams=2, no_repeat_ngram_size=3
                )
            preds.extend(normalize(p) for p in tok.batch_decode(gen, skip_special_tokens=True))
        refs = [normalize(r["target"]) for r in rows]
        chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
        bleu = sacrebleu.corpus_bleu(preds, [refs]).score
        metrics[lang] = {"n": len(rows), "chrF++": round(chrf, 3), "BLEU": round(bleu, 3)}
        print(lang, metrics[lang], flush=True)
        for r, p in zip(rows, preds):
            preds_all.append({**r, "pred": p})
    return metrics, preds_all


def main() -> None:
    print("torch", torch.__version__, "cuda", torch.cuda.is_available(), flush=True)
    if torch.cuda.is_available():
        print("gpu", torch.cuda.get_device_name(0), flush=True)

    train_rows, dev_rows = build_split()
    print("train rows", len(train_rows), "dev rows", len(dev_rows), flush=True)
    print("train by lang", dict(collections.Counter(r["src_lang"] for r in train_rows)), flush=True)
    print("train by license", dict(collections.Counter(r["license"] for r in train_rows)), flush=True)

    tok = AutoTokenizer.from_pretrained(MODEL_DIR)
    dtype = torch.float32
    if PRECISION == "bf16":
        dtype = torch.bfloat16
    elif PRECISION == "fp16":
        dtype = torch.float16
    model = AutoModelForSeq2SeqLM.from_pretrained(MODEL_DIR, torch_dtype=dtype)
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

    train_ds = PairDataset(train_rows, tok, MAX_LEN)
    collator = DataCollatorForSeq2Seq(
        tok, model=model, label_pad_token_id=-100, pad_to_multiple_of=8
    )
    lang_counts = collections.Counter(train_ds.langs)
    weights = [LANG_WEIGHTS.get(lang, 0.0) / max(1, lang_counts[lang]) for lang in train_ds.langs]
    sampler = WeightedRandomSampler(weights, num_samples=len(train_ds), replacement=True)
    print("weighted sampler:", LANG_WEIGHTS, dict(lang_counts), flush=True)

    def build_args(batch: int, accum: int):
        return make_training_args(
            output_dir=str(WORK / "ckpt"),
            per_device_train_batch_size=batch,
            gradient_accumulation_steps=accum,
            learning_rate=2e-5,
            max_steps=MAX_STEPS,
            warmup_steps=150,
            weight_decay=0.01,
            logging_steps=50,
            save_steps=500,
            save_total_limit=4,
            eval_strategy="no",
            fp16=PRECISION == "fp16",
            bf16=PRECISION == "bf16",
            report_to="none",
            gradient_checkpointing=True,
            remove_unused_columns=False,
            dataloader_num_workers=2,
            lr_scheduler_type="cosine",
            max_grad_norm=1.0,
            seed=42,
        )

    callbacks = [NaNGuard(), TimeLimit()]
    trainer = None
    for batch, accum in ((8, 4), (4, 8), (2, 16)):
        args = build_args(batch, accum)
        trainer = WeightedSeq2SeqTrainer(
            model=model,
            args=args,
            train_dataset=train_ds,
            data_collator=collator,
            train_sampler=sampler,
            processing_class=tok,
            callbacks=callbacks,
        )
        try:
            resume = find_resume()
            if resume is not None:
                print("resuming from", resume, flush=True)
                trainer.train(resume_from_checkpoint=str(resume))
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

    metrics, preds_all = evaluate(model, tok, EVAL_DIR)
    (WORK / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (WORK / "predictions.jsonl").open("w", encoding="utf-8") as fh:
        for row in preds_all:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    info = {
        "base_model": MODEL_DIR,
        "train_rows": len(train_rows),
        "dev_rows": len(dev_rows),
        "max_steps": MAX_STEPS,
        "steps": trainer.state.global_step,
        "precision": PRECISION,
        "max_len": MAX_LEN,
        "lang_weights": LANG_WEIGHTS,
        "elapsed_s": round(time.time() - T_START, 1),
        "license": "Code/adapter CC0-1.0; base and combined weights Apache-2.0; data CC-BY-SA-4.0",
    }
    (WORK / "run_info.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("DONE", json.dumps(info, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
