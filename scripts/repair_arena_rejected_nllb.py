#!/usr/bin/env python3
"""Generate resumable, research-only Japanese-to-Bengali repair candidates."""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path

import ctranslate2
from transformers import AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anukom.config import lang_code
INPUT = ROOT / "data/unified/curated/ja-bn/incoming/arena_claude/reviewed/arena_rejected_archive.jsonl"
OUT = ROOT / "data/unified/curated/ja-bn/incoming/arena_claude/reviewed/arena_repair_candidates_nllb_research_only.jsonl"
MODEL = ROOT / "models/nllb-600m-ct2"
TOKENIZER = ROOT / "models/nllb-600m"
BATCH = 64

def norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text).strip()
    return (text.replace("\u09af\u09bc", "\u09df")
                .replace("\u09a1\u09bc", "\u09dc")
                .replace("\u09a2\u09bc", "\u09dd"))

rows = [json.loads(line) for line in INPUT.open(encoding="utf-8") if line.strip()]
done = set()
if OUT.exists():
    with OUT.open(encoding="utf-8") as f:
        done = {str(json.loads(line)["id"]) for line in f if line.strip()}
tok = AutoTokenizer.from_pretrained(str(TOKENIZER))
tok.src_lang = lang_code("ja", "nllb")
model = ctranslate2.Translator(str(MODEL), device="cuda", compute_type="int8_float16")
pending = [r for r in rows if str(r["id"]) not in done]
with OUT.open("a", encoding="utf-8", newline="\n") as out:
    for start in range(0, len(pending), BATCH):
        batch = pending[start:start+BATCH]
        src = [tok.convert_ids_to_tokens(tok.encode(r["source"])) for r in batch]
        pref = [[lang_code("bn", "nllb")] for _ in batch]
        results = model.translate_batch(src, target_prefix=pref, beam_size=4,
                                        max_decoding_length=256, no_repeat_ngram_size=3)
        for row, result in zip(batch, results):
            tokens = result.hypotheses[0]
            bn_code = lang_code("bn", "nllb")
            if tokens and tokens[0] == bn_code:
                tokens = tokens[1:]
            proposal = norm(tok.decode(tok.convert_tokens_to_ids(tokens)))
            outrow = dict(row)
            outrow["original_target"] = row["target"]
            outrow["proposed_target"] = proposal
            outrow["repair_status"] = "candidate_unverified"
            outrow["repair_model"] = "facebook/nllb-200-distilled-600M"
            outrow["repair_model_license"] = "CC-BY-NC-4.0; research-only"
            out.write(json.dumps(outrow, ensure_ascii=False) + "\n")
        out.flush()
        print(f"{min(start+BATCH,len(pending))}/{len(pending)}; total candidates {len(done)+min(start+BATCH,len(pending))}", flush=True)
