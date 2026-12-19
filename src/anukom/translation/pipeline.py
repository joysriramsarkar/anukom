"""Inference pipeline: normalize → detect → segment → translate → validate."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import ctranslate2
from transformers import AutoTokenizer

from anukom.config import lang_code
from anukom.data.entities import entity_ok
from anukom.data.langid import LangId
from anukom.data.normalize import bengali_ratio, normalize_text

SENT_SPLIT = re.compile(r"(?<=[.!?।])\s+|(?<=[。！？])(?!$)\s*")
SUPPORTED = {"en", "zh", "ja", "ko"}


@dataclass
class TranslationResult:
    text: str
    source_lang: str
    target_lang: str = "bn"
    warnings: list[str] = field(default_factory=list)


class Translator:
    def __init__(
        self,
        model_dir: str,
        tokenizer_dir: str | None = None,
        *,
        family: str = "nllb",
        device: str = "cpu",
        compute_type: str = "int8",
        beam_size: int = 4,
        max_length: int = 256,
        lid_model: str | None = None,
    ):
        self.family = family
        self.beam_size = beam_size
        self.max_length = max_length
        self.tok = AutoTokenizer.from_pretrained(tokenizer_dir or model_dir)
        self.model = ctranslate2.Translator(model_dir, device=device, compute_type=compute_type)
        self.lid = LangId(lid_model) if lid_model else None

    def detect(self, text: str) -> str:
        if self.lid is None:
            return "en"
        lang, score = self.lid.predict(text)
        return lang if lang in SUPPORTED and score >= 0.5 else "en"

    def _translate_one(self, text: str, src_lang: str) -> str:
        if self.family == "nllb":
            self.tok.src_lang = lang_code(src_lang, "nllb")
            tokens = self.tok.convert_ids_to_tokens(self.tok.encode(text))
            prefix = [[lang_code("bn", "nllb")]]
        elif self.family == "madlad":
            tokens = self.tok.convert_ids_to_tokens(self.tok.encode("<2bn> " + text))
            prefix = None
        else:  # mt5
            name = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}[src_lang]
            tokens = self.tok.convert_ids_to_tokens(self.tok.encode(f"translate {name} to Bengali: {text}"))
            prefix = None
        result = self.model.translate_batch(
            [tokens],
            target_prefix=prefix,
            beam_size=self.beam_size,
            max_decoding_length=self.max_length,
            no_repeat_ngram_size=3,
        )[0]
        out_tokens = result.hypotheses[0]
        if self.family == "nllb" and out_tokens and out_tokens[0] == lang_code("bn", "nllb"):
            out_tokens = out_tokens[1:]
        return self.tok.decode(self.tok.convert_tokens_to_ids(out_tokens)).strip()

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
        out_parts = [self._translate_one(p, lang) for p in pieces]
        out = " ".join(out_parts)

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
            # Conservative: only replace a glossary term if the source used it and
            # the model left the source term untranslated.
            for src_term, bn_term in glossary.items():
                if src_term in text and src_term in out:
                    out = out.replace(src_term, bn_term)

        return TranslationResult(out, lang, warnings=warnings)
