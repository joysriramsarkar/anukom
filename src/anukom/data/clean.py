"""Pair-level cleaning filters.

These are deliberately conservative quality gates, not a replacement for
human review. Every rejection returns a machine-readable reason so the
pipeline can report which filter is too strict.
"""

from __future__ import annotations

from dataclasses import dataclass

from .entities import entity_ok
from .normalize import (
    bengali_ratio,
    has_repeated_ngram,
    latin_ratio,
    length_ratio,
    word_count,
)


@dataclass(frozen=True)
class FilterConfig:
    min_words: int = 1
    max_words: int = 100
    min_ratio: float = 0.5
    max_ratio: float = 2.0
    min_bn_ratio: float = 0.75
    max_target_latin_ratio: float = 0.30
    check_entities: bool = True
    max_ngram_repeat: int = 3
    lid_min_words: int = 5
    lid_min_score: float = 0.60


def filter_pair(
    src: str,
    tgt: str,
    *,
    src_lang: str = "en",
    tgt_lang: str = "bn",
    lid=None,
    cfg: FilterConfig = FilterConfig(),
) -> tuple[bool, str]:
    if not src or not tgt:
        return False, "empty"
    if len(src) < 2 or len(tgt) < 2:
        return False, "too_short_chars"

    sw, tw = word_count(src), word_count(tgt)
    if sw < cfg.min_words or tw < cfg.min_words:
        return False, "too_few_words"
    if sw > cfg.max_words or tw > cfg.max_words:
        return False, "too_many_words"

    ratio = length_ratio(src, tgt)
    if ratio < cfg.min_ratio:
        return False, "length_ratio_low"
    if ratio > cfg.max_ratio:
        return False, "length_ratio_high"

    if src.strip().casefold() == tgt.strip().casefold():
        return False, "copy"

    if tgt_lang == "bn" and bengali_ratio(tgt) < cfg.min_bn_ratio:
        return False, "target_not_bengali"
    if tgt_lang == "bn" and latin_ratio(tgt) > cfg.max_target_latin_ratio:
        return False, "target_too_much_latin"

    if "<" in src and ">" in src:
        return False, "html_or_template"
    if "{{" in src or "}}" in src:
        return False, "template_braces"

    if has_repeated_ngram(tgt, n=3, max_count=cfg.max_ngram_repeat):
        return False, "repetition"

    if cfg.check_entities:
        ok, reason = entity_ok(src, tgt)
        if not ok:
            return False, reason

    if lid is not None and sw >= cfg.lid_min_words:
        pred, score = lid.predict(src)
        if score >= cfg.lid_min_score and pred != src_lang:
            return False, f"src_lang_{pred}"

    return True, "ok"
