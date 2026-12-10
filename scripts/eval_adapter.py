#!/usr/bin/env python3
"""Load the Kaggle LoRA adapter on local mT5-base and inspect outputs."""

from __future__ import annotations

import sys
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "models" / "mt5-base"
ADAPTER = ROOT / "models" / "anukom-adapter-2500"

PROMPTS = [
    ("en", "The government announced new measures to address the economic crisis."),
    ("en", "She has been living in Dhaka for five years."),
    ("zh", "这是一个测试句子。"),
    ("ja", "ご利用前に必ず注意事項をご確認ください。"),
    ("ko", "결제가 완료되면 확인 이메일을 보내드립니다."),
]
LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}


def main() -> None:
    print("loading", BASE)
    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True)
    base = AutoModelForSeq2SeqLM.from_pretrained(
        BASE, local_files_only=True, torch_dtype=torch.float32
    )
    model = PeftModel.from_pretrained(base, ADAPTER, local_files_only=True)
    model.eval()

    for lang, text in PROMPTS:
        prompt = f"translate {LANGS[lang]} to Bengali: {text}"
        enc = tok(prompt, return_tensors="pt", truncation=True, max_length=256)
        with torch.inference_mode():
            gen = model.generate(
                **enc,
                max_new_tokens=128,
                num_beams=2,
                no_repeat_ngram_size=3,
            )
        out = tok.decode(gen[0], skip_special_tokens=True)
        print(f"\n[{lang}] {text}\n  -> {out}")


if __name__ == "__main__":
    main()
