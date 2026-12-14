"""Gate-1 tiny-set preparation + tokenizer/label integrity check.

Sentence-splits the verified bn-ja corpus, takes a seeded stratified sample
(100 train / 20 held-out ja->bn pairs), verifies with the mT5 tokenizer that
inputs/labels encode and decode correctly with no truncation, and writes
data/interim/_tiny100_train.jsonl + _tiny20_heldout.jsonl.
"""

import json
import random
from collections import defaultdict
from pathlib import Path

from transformers import AutoTokenizer

SRC = Path("data/good quality/bn_ja_all_by_category.json")
tok = AutoTokenizer.from_pretrained("models/mt5-base")

doc = json.loads(SRC.read_text(encoding="utf-8"))
by_cat = defaultdict(list)
for cat, items in doc["categories"].items():
    for x in items:
        bn_sents = [s.strip() + "।" for s in x["bn"].split("।") if s.strip()]
        ja_sents = [s.strip() + "。" for s in x["ja"].split("。") if s.strip()]
        if len(bn_sents) != len(ja_sents) or not bn_sents:
            continue
        for ja, bn in zip(ja_sents, bn_sents):
            if len(ja) <= 90 and len(bn) <= 170:
                by_cat[cat].append({"src_lang": "ja", "tgt_lang": "bn", "source": ja, "target": bn, "category": cat})

rng = random.Random(42)
pool = []
cats = sorted(by_cat)
for c in cats:
    rng.shuffle(by_cat[c])
# round-robin across categories for stratification
i = 0
while len(pool) < 400:
    progressed = False
    for c in cats:
        if i < len(by_cat[c]):
            pool.append(by_cat[c][i]); progressed = True
    if not progressed:
        break
    i += 1

train, heldout = pool[:100], pool[100:120]
for name, rows in [("data/interim/_tiny100_train.jsonl", train), ("data/interim/_tiny20_heldout.jsonl", heldout)]:
    p = Path(name)
    p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print("wrote", name, len(rows))

# tokenizer / label integrity (exact code path of train/train_seq2seq.py mt5)
ok = trunc = decode_ok = 0
max_src = max_tgt = 0
for r in train + heldout:
    src = f"translate Japanese to Bengali: {r['source']}"
    enc = tok(src, max_length=128, truncation=True)["input_ids"]
    lab = tok(r["target"], max_length=128, truncation=True)["input_ids"]
    full_src = tok(src)["input_ids"]; full_lab = tok(r["target"])["input_ids"]
    trunc += (len(full_src) > 128) + (len(full_lab) > 128)
    max_src = max(max_src, len(full_src)); max_tgt = max(max_tgt, len(full_lab))
    dec = tok.decode(lab, skip_special_tokens=True).strip()
    decode_ok += dec == r["target"].strip()
    ok += 1
print(f"checked={ok} truncated_pairs={trunc} label_decode_exact={decode_ok}/{ok} max_src_tokens={max_src} max_tgt_tokens={max_tgt}")
for r in train[:3]:
    src = f"translate Japanese to Bengali: {r['source']}"
    print("\nINPUT_IDS:", tok(src)["input_ids"][:20], "...")
    print("DECODED IN :", tok.decode(tok(src)["input_ids"], skip_special_tokens=True))
    print("LABELS dec :", tok.decode(tok(r["target"])["input_ids"], skip_special_tokens=True))
