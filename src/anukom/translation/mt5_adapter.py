"""mT5 + LoRA adapter inference (Apache-2.0 track).

Loads the locally trained mT5-base LoRA adapter with PEFT/transformers instead
of CTranslate2. Used by the demo app for the Apache track while the NLLB engine
stays the research baseline.
"""

from __future__ import annotations

import re

import torch
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

from anukom.data.entities import entity_ok
from anukom.data.langid import LangId
from anukom.data.normalize import bengali_ratio, normalize_text
from anukom.translation.pipeline import SENT_SPLIT, SUPPORTED, TranslationResult

LANGS = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}


class MT5Translator:
    """mT5-base + LoRA adapter (the trained Apache-track model)."""

    def __init__(
        self,
        model_dir: str,
        adapter_dir: str,
        *,
        device: str = "cpu",
        max_new_tokens: int = 160,
        num_beams: int = 2,
        lid_model: str | None = None,
    ):
        self.device = torch.device(device)
        self.max_new_tokens = max_new_tokens
        self.num_beams = num_beams
        self.tok = AutoTokenizer.from_pretrained(model_dir)
        dtype = torch.float32
        if self.device.type == "cuda" and torch.cuda.is_bf16_supported():
            dtype = torch.bfloat16
        base = AutoModelForSeq2SeqLM.from_pretrained(model_dir, torch_dtype=dtype)
        self.model = PeftModel.from_pretrained(base, adapter_dir).to(self.device).eval()
        self.lid = LangId(lid_model) if lid_model else None

    def load_adapter(self, adapter_name: str, adapter_dir: str) -> None:
        """Load an extra LoRA adapter onto the shared base model (no extra base weights)."""
        if adapter_name not in self.model.peft_config:
            self.model.load_adapter(adapter_dir, adapter_name=adapter_name)

    def set_adapter(self, adapter_name: str) -> None:
        """Switch the active adapter (caller must serialize concurrent switches)."""
        self.model.set_adapter(adapter_name)

    def detect(self, text: str) -> str:
        if self.lid is None:
            return "en"
        lang, score = self.lid.predict(text)
        return lang if lang in SUPPORTED and score >= 0.5 else "en"

    @torch.inference_mode()
    def _translate_one(self, text: str, src_lang: str) -> str:
        prompt = f"translate {LANGS[src_lang]} to Bengali: {text}"
        enc = self.tok(prompt, return_tensors="pt", truncation=True, max_length=256).to(self.device)
        gen = self.model.generate(
            **enc,
            max_new_tokens=self.max_new_tokens,
            num_beams=self.num_beams,
            no_repeat_ngram_size=3,
        )
        return self.tok.batch_decode(gen, skip_special_tokens=True)[0].strip()

    def translate(
        self,
        text: str,
        *,
        src_lang: str = "auto",
        glossary: dict[str, str] | None = None,
        post_replace: dict[str, str] | None = None,
        segment: bool = True,
    ) -> TranslationResult:
        text = normalize_text(text)
        if not text:
            return TranslationResult("", "unknown")
        lang = self.detect(text) if src_lang == "auto" else src_lang
        if lang not in SUPPORTED:
            lang = self.detect(text)

        pieces = SENT_SPLIT.split(text) if segment else [text]
        pieces = [p for p in pieces if p.strip()]
        out = " ".join(self._translate_one(p, lang) for p in pieces)

        if post_replace:
            for wrong, right in post_replace.items():
                if wrong:
                    out = out.replace(wrong, right)

        warnings: list[str] = []
        ok, reason = entity_ok(text, out)
        if not ok:
            warnings.append(reason)
        if bengali_ratio(out) < 0.6:
            warnings.append("low_bengali_script")

        if glossary:
            for src_term, bn_term in glossary.items():
                if src_term in text and src_term in out:
                    out = out.replace(src_term, bn_term)

        return TranslationResult(out, lang, warnings=warnings)
