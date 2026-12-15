"""Local-GPU small test suite (RTX 2050): pipeline learning dynamics.

Tests (all mT5-base LoRA, train100 unless noted, prompt format identical
to train/train_seq2seq.py):
  T1 batch-overfit: 8 pairs, 200 steps, lr 3e-4
  T2 LR sweep on 100 pairs, 250 steps each: 3e-5 / 1e-4 / 3e-4
  T3 ablation at lr 3e-4, 250 steps: encoder-only vs decoder-only LoRA
     (both-rest reference = T2 lr3e-4 run, cf. Gate-1 GPU result)
Each run reports first/last train loss and generation chrF++ on train100
and held20 (beam 4). Results saved to reports/_local_gpu_tests.json.
"""

import gc
import json
import time

import sacrebleu
import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, DataCollatorForSeq2Seq, Seq2SeqTrainer, Seq2SeqTrainingArguments

tok = AutoTokenizer.from_pretrained("models/mt5-base")
train_rows = [json.loads(l) for l in open("data/interim/_tiny100_train.jsonl", encoding="utf-8")]
held_rows = [json.loads(l) for l in open("data/interim/_tiny20_heldout.jsonl", encoding="utf-8")]


class DS(torch.utils.data.Dataset):
    def __init__(self, rows):
        self.items = []
        for r in rows:
            enc = tok("translate Japanese to Bengali: " + r["source"], max_length=128, truncation=True)
            enc["labels"] = tok(r["target"], max_length=128, truncation=True)["input_ids"]
            self.items.append(enc)

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        return self.items[i]


def evaluate(model, rows):
    model.eval()
    preds = []
    for i in range(0, len(rows), 16):
        texts = ["translate Japanese to Bengali: " + r["source"] for r in rows[i:i + 16]]
        enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=128).to("cuda")
        with torch.inference_mode():
            gen = model.generate(**enc, max_new_tokens=64, num_beams=4, no_repeat_ngram_size=3)
        preds.extend(tok.batch_decode(gen, skip_special_tokens=True))
    refs = [r["target"] for r in rows]
    chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
    exact = sum(1 for p, r in zip(preds, refs) if p.strip() == r.strip())
    return round(float(chrf), 2), int(exact)


def run(name, rows, lr, max_steps, targets_mode="both"):
    print(f"\n===== {name} lr={lr} steps={max_steps} mode={targets_mode} n={len(rows)} =====", flush=True)
    t0 = time.time()
    base = AutoModelForSeq2SeqLM.from_pretrained("models/mt5-base", dtype=torch.bfloat16).cuda()
    base.config.use_cache = False
    if targets_mode == "both":
        targets = ["q", "k", "v", "o", "wi_0", "wi_1", "wo"]
    else:
        suffixes = ("q", "k", "v", "o", "wi_0", "wi_1", "wo")
        want = "encoder" if targets_mode == "enc" else "decoder"
        targets = [n for n, _ in base.named_modules()
                   if want in n and any(n.endswith("." + s) for s in suffixes)]
        print(f"  {targets_mode}-only target modules: {len(targets)}", flush=True)
    model = get_peft_model(base, LoraConfig(r=32, lora_alpha=64, lora_dropout=0.05,
                                            target_modules=targets, bias="none", task_type="SEQ_2_SEQ_LM"))
    model.enable_input_require_grads()
    model.gradient_checkpointing_enable()
    args = Seq2SeqTrainingArguments(
        output_dir=f"checkpoints/local_tests/{name}", per_device_train_batch_size=8,
        gradient_accumulation_steps=1, learning_rate=lr, max_steps=max_steps, warmup_steps=10,
        weight_decay=0.01, logging_steps=50, save_strategy="no", eval_strategy="no",
        report_to="none", bf16=True, lr_scheduler_type="cosine", remove_unused_columns=False,
        gradient_checkpointing=True, seed=42)
    collator = DataCollatorForSeq2Seq(tok, model=model, label_pad_token_id=-100, pad_to_multiple_of=8)
    trainer = Seq2SeqTrainer(model=model, args=args, train_dataset=DS(rows),
                             data_collator=collator, processing_class=tok)
    out = trainer.train()
    hist = [h for h in trainer.state.log_history if "loss" in h]
    first_loss = hist[0]["loss"] if hist else None
    last_loss = hist[-1]["loss"] if hist else None
    model.config.use_cache = True
    tr_chrf, tr_exact = evaluate(model, train_rows)
    he_chrf, he_exact = evaluate(model, held_rows)
    elapsed = round(time.time() - t0)
    rec = {"test": name, "lr": lr, "steps": max_steps, "mode": targets_mode, "n_train": len(rows),
           "first_loss": first_loss, "last_loss": last_loss,
           "train100_chrf": tr_chrf, "train_exact": tr_exact, "held20_chrf": he_chrf, "held_exact": he_exact,
           "seconds": elapsed}
    print("RESULT:", json.dumps(rec, ensure_ascii=False), flush=True)
    del model, base, trainer
    gc.collect()
    torch.cuda.empty_cache()
    return rec


results = []
results.append(run("overfit8", train_rows[:8], 3e-4, 200, "both"))
for lr in (3e-5, 1e-4, 3e-4):
    results.append(run(f"lr{lr:g}", train_rows, lr, 250, "both"))
results.append(run("enc_only", train_rows, 3e-4, 250, "enc"))
results.append(run("dec_only", train_rows, 3e-4, 250, "dec"))

print("\n===== SUMMARY =====")
for r in results:
    print(f"{r['test']:12s} lr={r['lr']:g} mode={r['mode']:5s} loss {r['first_loss']}->{r['last_loss']} "
          f"train100 chrF={r['train100_chrf']} exact={r['train_exact']} | held20 chrF={r['held20_chrf']} exact={r['held_exact']} | {r['seconds']}s")
with open("reports/_local_gpu_tests.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print("saved reports/_local_gpu_tests.json")
