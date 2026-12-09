#!/usr/bin/env python3
"""Fast CPU evaluation with CTranslate2 (INT8).

Example:
  python eval/eval_ct2.py --model models/nllb-600m-ct2 \
      --test data/eval/flores200_en_devtest.jsonl --family nllb --limit 200
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import ctranslate2
import sacrebleu
from transformers import AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from anukom.config import lang_code


def load_rows(path: Path, limit: int = 0) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
                if limit and len(rows) >= limit:
                    break
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--tokenizer", default=None)
    ap.add_argument("--family", choices=["nllb", "mt5", "madlad"], default="nllb")
    ap.add_argument("--test", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--beams", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-length", type=int, default=256)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--compute-type", default="int8")
    args = ap.parse_args()

    rows = load_rows(ROOT / args.test, args.limit)
    src_lang = rows[0]["src_lang"]
    tok_path = args.tokenizer or args.model
    tok = AutoTokenizer.from_pretrained(tok_path)
    translator = ctranslate2.Translator(args.model, device=args.device, compute_type=args.compute_type)

    preds: list[str] = []
    t0 = time.time()
    for i in range(0, len(rows), args.batch):
        batch = rows[i : i + args.batch]
        texts = [r["source"] for r in batch]
        if args.family == "nllb":
            tok.src_lang = lang_code(src_lang, "nllb")
            source_tokens = [tok.convert_ids_to_tokens(tok.encode(t)) for t in texts]
            prefix = [[lang_code("bn", "nllb")] for _ in texts]
        elif args.family == "mt5":
            source_tokens = [tok.convert_ids_to_tokens(tok.encode(t)) for t in texts]
            prefix = None
        else:  # madlad
            source_tokens = [tok.convert_ids_to_tokens(tok.encode("<2bn> " + t)) for t in texts]
            prefix = None

        results = translator.translate_batch(
            source_tokens,
            target_prefix=prefix,
            beam_size=args.beams,
            max_decoding_length=args.max_length,
            no_repeat_ngram_size=3,
        )
        for res in results:
            toks = res.hypotheses[0]
            if args.family == "nllb" and toks and toks[0] == lang_code("bn", "nllb"):
                toks = toks[1:]
            preds.append(tok.decode(tok.convert_tokens_to_ids(toks)))
        print(f"  {min(i + args.batch, len(rows))}/{len(rows)}  {time.time() - t0:.1f}s", flush=True)

    refs = [r["target"] for r in rows]
    chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2)
    bleu = sacrebleu.corpus_bleu(preds, [refs])
    print(f"\nchrF++ = {chrf.score:.2f}")
    print(f"BLEU   = {bleu.score:.2f}")
    print(f"latency/sentence = {(time.time() - t0) / max(len(rows), 1):.3f}s")

    out = args.out or f"reports/preds/ct2_{Path(args.model).name}_{Path(args.test).stem}.jsonl"
    out_path = ROOT / out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for r, p in zip(rows, preds):
            f.write(json.dumps({**r, "pred": p}, ensure_ascii=False) + "\n")
    print(f"predictions -> {out_path}")


if __name__ == "__main__":
    main()
