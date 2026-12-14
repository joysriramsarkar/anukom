"""Generate a self-contained Kaggle Gate-1 tiny-overfit kernel.

Embeds the 120 verified pairs (100 train + 20 held-out) so no dataset
upload is needed. The kernel: (1) evaluates the base mT5 zero-shot,
(2) LoRA-trains on the 100 pairs, (3) re-evaluates both sets and writes
metrics.json + predictions. Generated code is NOT committed (data policy);
regenerate locally with this builder.
"""

import json
from pathlib import Path

train = [json.loads(l) for l in open("data/interim/_tiny100_train.jsonl", encoding="utf-8")]
held = [json.loads(l) for l in open("data/interim/_tiny20_heldout.jsonl", encoding="utf-8")]

code = '''"""Gate-1 tiny-set overfit test: can the mT5 LoRA pipeline actually learn?

Embedded verified ja->bn pairs (100 train / 20 held-out, sentence-split from
the audited bn-ja corpus). Base zero-shot is measured BEFORE training, then
the same 100 pairs are trained on repeatedly. If the trained model cannot
raise chrF/exact-match on TRAIN pairs, the pipeline (tokenizer/labels/
optimizer) is broken. Held-out shows generalization sanity.
"""

import json
import subprocess
import sys
from pathlib import Path


def _drop_torchao():
    try:
        from importlib.metadata import version
        v = version("torchao")
        mj, mi = (int(x) for x in v.split(".")[:2])
        if (mj, mi) < (0, 16):
            subprocess.check_call([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"])
    except Exception:
        pass


def _ensure_peft():
    try:
        import peft
        if peft.__version__.split("+")[0] == "0.22.0":
            return
    except Exception:
        pass
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "peft==0.22.0", "sacrebleu"])


_drop_torchao()
_ensure_peft()

import sacrebleu
import torch
from peft import LoraConfig, PeftModel, get_peft_model
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, Seq2SeqTrainer, Seq2SeqTrainingArguments, DataCollatorForSeq2Seq

TRAIN = __TRAIN__
HELD = __HELD__
WORK = Path("/kaggle/working")


class DS(torch.utils.data.Dataset):
    def __init__(self, rows, tok):
        self.items = []
        for r in rows:
            src = "translate Japanese to Bengali: " + r["source"]
            enc = tok(src, max_length=128, truncation=True)
            enc["labels"] = tok(r["target"], max_length=128, truncation=True)["input_ids"]
            self.items.append(enc)

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        return self.items[i]


def evaluate(model, tok, rows, tag):
    model.eval()
    preds = []
    for i in range(0, len(rows), 16):
        texts = ["translate Japanese to Bengali: " + r["source"] for r in rows[i:i + 16]]
        enc = tok(texts, return_tensors="pt", padding=True, truncation=True).to("cuda")
        with torch.inference_mode():
            gen = model.generate(**enc, max_new_tokens=64, num_beams=4)
        preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
    refs = [r["target"] for r in rows]
    chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
    exact = sum(1 for p, r in zip(preds, refs) if p.strip() == r.strip())
    print(f"{tag}: chrF++ {chrf:.2f} exact {exact}/{len(rows)}")
    for r, p in list(zip(rows, preds))[:3]:
        print(" SRC:", r["source"][:70]); print(" PRED:", p[:90]); print(" REF :", r["target"][:90])
    return {"chrf": chrf, "exact": int(exact), "n": len(rows), "preds": preds}


def main():
    tok = AutoTokenizer.from_pretrained("google/mt5-base")
    base = AutoModelForSeq2SeqLM.from_pretrained("google/mt5-base", torch_dtype=torch.float32)
    base.config.use_cache = False
    print("=== BASE zero-shot ===")
    res = {}
    res["base_train"] = evaluate(base, tok, TRAIN, "base/train100")
    res["base_held"] = evaluate(base, tok, HELD, "base/held20")

    model = get_peft_model(base, LoraConfig(r=32, lora_alpha=64, lora_dropout=0.05,
        target_modules=["q", "k", "v", "o", "wi_0", "wi_1", "wo"], bias="none", task_type="SEQ_2_SEQ_LM"))
    model.enable_input_require_grads()
    model.print_trainable_parameters()
    model.gradient_checkpointing_enable()
    args = Seq2SeqTrainingArguments(
        output_dir=str(WORK / "ckpt"), per_device_train_batch_size=8, gradient_accumulation_steps=1,
        learning_rate=1e-4, max_steps=250, warmup_steps=10, weight_decay=0.01, logging_steps=25,
        save_strategy="no", eval_strategy="no", report_to="none", fp16=True,
        lr_scheduler_type="cosine", remove_unused_columns=False, dataloader_num_workers=2,
        gradient_checkpointing=True, seed=42)
    collator = DataCollatorForSeq2Seq(tok, model=model, label_pad_token_id=-100, pad_to_multiple_of=8)
    trainer = Seq2SeqTrainer(model=model, args=args, train_dataset=DS(TRAIN, tok),
                             data_collator=collator, processing_class=tok)
    out = trainer.train()
    print("TRAIN_LOG:", out.log_history[:2], "...", out.log_history[-2:])
    model.config.use_cache = True
    print("=== TRAINED ===")
    res["trained_train"] = evaluate(model, tok, TRAIN, "trained/train100")
    res["trained_held"] = evaluate(model, tok, HELD, "trained/held20")
    metrics = {k: {kk: vv for kk, vv in v.items() if kk != "preds"} for k, v in res.items()}
    metrics["train_log_first"] = out.log_history[0] if out.log_history else None
    metrics["train_log_last"] = out.log_history[-1] if out.log_history else None
    (WORK / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    with (WORK / "predictions.jsonl").open("w", encoding="utf-8") as f:
        for tag, rows in (("train", TRAIN), ("held", HELD)):
            key = f"trained_{'train' if tag == 'train' else 'held'}"
            for r, p in zip(rows, res[key]["preds"]):
                f.write(json.dumps({**r, "split": tag, "pred": p}, ensure_ascii=False) + "\\n")
    print("DONE", metrics)


if __name__ == "__main__":
    main()
'''

code = code.replace("__TRAIN__", repr(train)).replace("__HELD__", repr(held))
out_dir = Path("kaggle/tiny_gate1")
out_dir.mkdir(parents=True, exist_ok=True)
(out_dir / "train.py").write_text(code, encoding="utf-8")
meta = {
    "id": "joysriramsarkar/anukom-tiny-overfit-gate1",
    "title": "anukom tiny overfit gate1",
    "code_file": "train.py",
    "language": "python",
    "kernel_type": "script",
    "is_private": True,
    "enable_gpu": True,
    "enable_tpu": False,
    "enable_internet": True,
    "dataset_sources": [],
    "competition_sources": [],
    "kernel_sources": [],
    "model_sources": [],
}
(out_dir / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
print("wrote", out_dir / "train.py", len(code), "bytes")
