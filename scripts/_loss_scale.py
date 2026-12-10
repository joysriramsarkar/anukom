"""Sanity check: what does mT5-base loss look like on our bn targets?"""

import json
import statistics

import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, DataCollatorForSeq2Seq

from pathlib import Path

BASE = Path("models/mt5-base")
LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}

tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True)
model = (
    AutoModelForSeq2SeqLM.from_pretrained(BASE, local_files_only=True, dtype=torch.float32)
    .eval()
)

rows = []
with open("data/processed/train_v1_balanced.jsonl", encoding="utf-8") as f:
    for line in f:
        rows.append(json.loads(line))
        if len(rows) >= 8:
            break

feats = []
for r in rows:
    lang = r.get("src_lang", "en")
    src = "translate " + LANGS.get(lang, "English") + " to Bengali: " + r["source"]
    enc = tok(src, max_length=256, truncation=True)
    enc["labels"] = tok(r["target"], max_length=256, truncation=True)["input_ids"]
    feats.append(enc)

coll = DataCollatorForSeq2Seq(
    tok, model=model, label_pad_token_id=-100, pad_to_multiple_of=8
)

per = []
for i in range(len(feats)):
    batch = coll([feats[i]])
    ntok = int((batch["labels"] != -100).sum())
    with torch.inference_mode():
        out = model(**batch)
    per.append((rows[i].get("src_lang"), ntok, float(out.loss)))
    print(
        rows[i].get("src_lang"),
        "label_tokens=",
        ntok,
        "mean_CE=",
        round(float(out.loss), 3),
        "sum_CE=",
        round(float(out.loss) * ntok, 1),
    )

print("---")
print("avg mean_CE", round(statistics.mean(p[2] for p in per), 3))
print("avg label tokens", round(statistics.mean(p[1] for p in per), 1))
print("avg sum_CE", round(statistics.mean(p[2] * p[1] for p in per), 1))
