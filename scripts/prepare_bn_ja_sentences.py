"""Sentence-split the merged bn-ja corpus for training (paragraph-level split).

90% of paragraphs -> train sentences, 10% -> held-out sentences (seed 42).
Only aligned sentence pairs (bn danda count == ja period count) are used.
"""

import json
import random
from pathlib import Path

doc = json.loads(Path("data/good quality/bn_ja_all_by_category.json").read_text(encoding="utf-8"))
paras = [r for v in doc["categories"].values() for r in v]
rng = random.Random(42)
rng.shuffle(paras)
cut = int(len(paras) * 0.9)
train_paras, held_paras = paras[:cut], paras[cut:]


def sentences(paras, tag):
    rows, skipped = [], 0
    for x in paras:
        bn_s = [s.strip() + "।" for s in x["bn"].split("।") if s.strip()]
        ja_s = [s.strip() + "。" for s in x["ja"].split("。") if s.strip()]
        if len(bn_s) != len(ja_s):
            skipped += 1
            continue
        for ja, bn in zip(ja_s, bn_s):
            if len(ja) > 90 or len(bn) > 170:
                skipped += 1
                continue
            rows.append({
                "id": f"{x['source_file']}#{x['source_id']}",
                "src_lang": "ja", "tgt_lang": "bn",
                "source": ja, "target": bn, "category": x["category"],
            })
    print(f"{tag}: paragraphs={len(paras)} sentences={len(rows)} skipped_items={skipped}")
    return rows


train_rows = sentences(train_paras, "train")
held_rows = sentences(held_paras, "heldout")
for name, rows in [("data/interim/bnja_train_sentences.jsonl", train_rows),
                   ("data/interim/bnja_heldout_sentences.jsonl", held_rows)]:
    Path(name).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print("wrote", name, len(rows))
