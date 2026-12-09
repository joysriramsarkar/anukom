"""Unicode, punctuation and digit normalization for Bangla/English/CJK text.

The goal is conservative normalization: fix encoding artefacts and whitespace,
but never rewrite the linguistic content.
"""

from __future__ import annotations

import html
import re
import unicodedata

import regex

CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
ZW_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")
TAG_RE = re.compile(r"<[^>]{1,200}>")
MULTISPACE_RE = re.compile(r"[ \t\u00a0]+")
MULTINEWLINE_RE = re.compile(r"\n{3,}")
SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,;:!?।])")
SPACE_AFTER_OPEN_RE = re.compile(r"([(\[{])\s+")

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
ASCII_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")

WORD_RE = regex.compile(r"[\p{L}\p{M}]+")
BENGALI_CHAR_RE = re.compile(r"[\u0980-\u09FF]")
BENGALI_EXCLUDE_RE = re.compile(r"[০-৯।॥৳৺]")
LATIN_LETTER_RE = regex.compile(r"\p{Latin}")


def normalize_text(
    text: str,
    *,
    strip_html: bool = True,
    strip_zero_width: bool = True,
    digits: str = "keep",
    normalize_punct: bool = True,
) -> str:
    """Normalize a single string.

    digits: "keep" | "ascii" | "bengali"
    """
    if not isinstance(text, str):
        return ""

    text = unicodedata.normalize("NFC", text)
    text = CONTROL_RE.sub("", text)

    if strip_html:
        text = TAG_RE.sub(" ", text)
        text = html.unescape(text)

    if strip_zero_width:
        text = ZW_RE.sub("", text)

    text = text.replace("\u00a0", " ").replace("\u202f", " ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = MULTISPACE_RE.sub(" ", text)
    text = MULTINEWLINE_RE.sub("\n\n", text)

    if normalize_punct:
        text = text.replace("||", "।").replace("॥", "।")
        text = re.sub(r"।{2,}", "।", text)
        text = text.replace("…", "...")
        text = text.replace("–", "-").replace("—", "-")

    if digits == "ascii":
        text = text.translate(BN_DIGITS)
    elif digits == "bengali":
        text = text.translate(ASCII_DIGITS)

    text = SPACE_BEFORE_PUNCT_RE.sub(r"\1", text)
    text = SPACE_AFTER_OPEN_RE.sub(r"\1", text)
    text = re.sub(r"\s+([)\]}])", r"\1", text)
    return text.strip()


def words(text: str) -> list[str]:
    return WORD_RE.findall(text)


def word_count(text: str) -> int:
    return len(words(text))


def char_count(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


CJK_RE = regex.compile(r"[\p{Han}\p{Hiragana}\p{Katakana}\p{Hangul}]")


def is_cjk(text: str) -> bool:
    return bool(CJK_RE.search(text))


def _script_counts(text: str) -> tuple[int, int]:
    # Bengali dependent vowels (matras) are marks, not letters; count the whole
    # script block and only exclude digits/punctuation.
    bn_chars = len(BENGALI_CHAR_RE.findall(text)) - len(BENGALI_EXCLUDE_RE.findall(text))
    latin_chars = len(LATIN_LETTER_RE.findall(text))
    return max(bn_chars, 0), latin_chars


def bengali_ratio(text: str) -> float:
    bn_chars, latin_chars = _script_counts(text)
    total = bn_chars + latin_chars
    return bn_chars / total if total else 0.0


def latin_ratio(text: str) -> float:
    bn_chars, latin_chars = _script_counts(text)
    total = bn_chars + latin_chars
    return latin_chars / total if total else 0.0


def length_ratio(src: str, tgt: str, src_lang: str | None = None) -> float:
    if src_lang in {"zh", "ja"}:
        return char_count(tgt) / max(char_count(src), 1)
    sw, tw = word_count(src), word_count(tgt)
    if sw == 0:
        return 0.0
    return tw / sw


def has_repeated_ngram(text: str, n: int = 3, max_count: int = 3) -> bool:
    ws = [w.casefold() for w in words(text)]
    if len(ws) < n:
        return False
    counts: dict[tuple[str, ...], int] = {}
    for i in range(len(ws) - n + 1):
        gram = tuple(ws[i : i + n])
        counts[gram] = counts.get(gram, 0) + 1
        if counts[gram] > max_count:
            return True
    return False
