"""Generate high-quality Bengali targets for CJK sources with MADLAD-400-3B-MT.

Runs as a Kaggle script kernel on T4. Reads train_v1_balanced.jsonl, keeps
ja/ko/zh rows, translates with the Apache-2.0 MADLAD teacher and writes JSONL
incrementally so partial output survives a session limit.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

subprocess.run(
    [sys.executable, "-m", "pip", "install", "-q", "-U", "bitsandbytes>=0.46.1"],
    check=True,
)

import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, BitsAndBytesConfig

t0 = time.time()
TIME_BUDGET = 8 * 3600
MAX_NEW = 160
BATCH = 8
TEACHER = "google/madlad400-3b-mt"

WORK = Path("/kaggle/working")
WORK.mkdir(parents=True, exist_ok=True)
OUT = WORK / "madlad_synth_bn.jsonl"

hits = list(Path("/kaggle/input").rglob("train_v1_balanced.jsonl"))
if not hits:
    print("input dirs:", [p.name for p in Path("/kaggle/input").iterdir()])
    raise FileNotFoundError("train_v1_balanced.jsonl not found")
INPUT = hits[0]
print("using input:", INPUT)

rows = [json.loads(line) for line in open(INPUT, encoding="utf-8")]
rows = [r for r in rows if r.get("src_lang") in ("ja", "ko", "zh")]
order = {"ja": 0, "ko": 1, "zh": 2}
rows.sort(key=lambda r: order[r["src_lang"]])
print("candidates:", len(rows))

tok = AutoTokenizer.from_pretrained(TEACHER)
bnb = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_compute_dtype=torch.float16,
    bnb_4bit_quant_type="nf4",
)
model = AutoModelForSeq2SeqLM.from_pretrained(TEACHER, quantization_config=bnb, device_map={"": 0})
model.eval()
print("model loaded", f"{time.time() - t0:.0f}s", flush=True)

n = 0
with open(OUT, "a", encoding="utf-8") as f:
    for i in range(0, len(rows), BATCH):
        if time.time() - t0 > TIME_BUDGET:
            print("time budget reached at", i, flush=True)
            break
        batch = rows[i : i + BATCH]
        texts = ["<2bn> " + r["source"] for r in batch]
        enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=256).to("cuda")
        with torch.inference_mode():
            gen = model.generate(**enc, max_new_tokens=MAX_NEW, num_beams=1)
        preds = tok.batch_decode(gen, skip_special_tokens=True)
        for r, p in zip(batch, preds):
            f.write(
                json.dumps(
                    {
                        "id": "madlad-" + r["id"],
                        "src_lang": r["src_lang"],
                        "tgt_lang": "bn",
                        "source": r["source"],
                        "target": p,
                        "teacher": TEACHER,
                        "provenance": "synthetic:madlad400-3b-mt",
                        "license": "Apache-2.0 teacher; synthetic output",
                        "license_tier": "open",
                        "split": "train",
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
        n += len(preds)
        f.flush()
        if (i // BATCH) % 50 == 0:
            print(i, n, f"{time.time() - t0:.0f}s", flush=True)

print("generated", n, "in", f"{time.time() - t0:.0f}s", flush=True)
