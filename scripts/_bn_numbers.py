"""Bengali/Unicode-digit number normalization shared by QA and filter scripts.

`numbers(text)` returns a sorted multiset of integer values found in `text`,
combining two views of the same sentence:

- digit runs (ASCII, Bengali ০-৯, and any other Unicode decimal digits), with
  thousands separators like ``1,000`` collapsed first;
- Bengali number words (``দুই``, ``পঁচিশ``, ``একশো``, ``এক হাজার``, ``পাঁচ কোটি``),
  evaluated as additive/multiplicative expressions.

This lets ``"2"`` match ``"২"`` and ``"দুই"`` instead of flagging a false
mismatch, while ``"2"`` vs ``"তিন"`` still differs.

Deliberately conservative: lone ambiguous words are ignored (``এক`` as the
article "a", ``নয়`` as the contracted negative "is not"), pure multiplier runs
(``হাজার হাজার মানুষ`` = "thousands of people") are ignored, and inflected or
classifier forms (``তিনটি``, ``হাজারের``) do not match, so the check never
invents a number that is not clearly present.
"""
from __future__ import annotations

import re

BN_DIG = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

_SMALL = {
    "শূন্য": 0, "এক": 1, "দুই": 2, "দু": 2, "তিন": 3, "চার": 4, "পাঁচ": 5,
    "ছয়": 6, "সাত": 7, "আট": 8, "নয়": 9, "দশ": 10, "এগারো": 11, "বারো": 12,
    "তেরো": 13, "চৌদ্দ": 14, "পনেরো": 15, "ষোল": 16, "সতেরো": 17, "আঠারো": 18,
    "উনিশ": 19, "বিশ": 20, "একুশ": 21, "বাইশ": 22, "তেইশ": 23, "চব্বিশ": 24,
    "পঁচিশ": 25, "ছাব্বিশ": 26, "সাতাশ": 27, "আঠাশ": 28, "ঊনত্রিশ": 29,
    "ত্রিশ": 30, "তিরিশ": 30, "একত্রিশ": 31, "বত্রিশ": 32, "তেত্রিশ": 33,
    "চৌত্রিশ": 34, "পঁয়ত্রিশ": 35, "ছত্রিশ": 36, "সাঁইত্রিশ": 37, "আটত্রিশ": 38,
    "ঊনচল্লিশ": 39, "চল্লিশ": 40, "একচল্লিশ": 41, "বিয়াল্লিশ": 42, "তেতাল্লিশ": 43,
    "চুয়াল্লিশ": 44, "পঁয়তাল্লিশ": 45, "ছেচল্লিশ": 46, "সাতচল্লিশ": 47,
    "আটচল্লিশ": 48, "ঊনপঞ্চাশ": 49, "পঞ্চাশ": 50, "একান্ন": 51, "বায়ান্ন": 52,
    "তিপ্পান্ন": 53, "চুয়ান্ন": 54, "পঞ্চান্ন": 55, "ছাপ্পান্ন": 56, "সাতান্ন": 57,
    "আটান্ন": 58, "ঊনষাট": 59, "ষাট": 60, "একষট্টি": 61, "বাষট্টি": 62,
    "তেষট্টি": 63, "চৌষট্টি": 64, "পঁয়ষট্টি": 65, "ছেষট্টি": 66, "সাতষট্টি": 67,
    "আটষট্টি": 68, "ঊনসত্তর": 69, "সত্তর": 70, "একাত্তর": 71, "বাহাত্তর": 72,
    "তিয়াত্তর": 73, "চুয়াত্তর": 74, "পঁচাত্তর": 75, "ছিয়াত্তর": 76,
    "সাতাত্তর": 77, "আটাত্তর": 78, "ঊনআশি": 79, "আশি": 80, "একাশি": 81,
    "বিরাশি": 82, "তিরাশি": 83, "চুরাশি": 84, "পঁচাশি": 85, "ছিয়াশি": 86,
    "সাতাশি": 87, "আটাশি": 88, "ঊননব্বই": 89, "নব্বই": 90, "একানব্বই": 91,
    "বিরানব্বই": 92, "তিরানব্বই": 93, "চুরানব্বই": 94, "পঁচানব্বই": 95,
    "ছিয়ানব্বই": 96, "সাতানব্বই": 97, "আটানব্বই": 98, "নিরানব্বই": 99,
}
_MULT = {"শ": 100, "শো": 100, "শত": 100, "হাজার": 1000, "লাখ": 100000, "লক্ষ": 100000, "কোটি": 10000000}
_HUNDRED_SUFFIXES = ("শো", "শ")
_AMBIGUOUS_LONE = {1, 9}  # এক (article "a"), নয় (contracted "is not")
_TOKEN = re.compile(r"[\u0980-\u09ff]+")
_DIGITS = re.compile(r"\d+")


def digit_numbers(text: str) -> list[int]:
    """Integer values of digit runs (any Unicode decimal digit), commas collapsed."""
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    return [int(x) for x in _DIGITS.findall(s)]


def _token_value(tok: str) -> tuple[str, int] | None:
    if tok in _SMALL:
        return ("s", _SMALL[tok])
    if tok in _MULT:
        return ("m", _MULT[tok])
    for suf in _HUNDRED_SUFFIXES:
        if tok.endswith(suf) and tok[: -len(suf)] in _SMALL:
            return ("s", _SMALL[tok[: -len(suf)]] * 100)
    return None


def _eval_run(run: list[tuple[str, int]]) -> int | None:
    kinds = [k for k, _ in run]
    if len(run) == 1:
        kind, val = run[0]
        if kind == "s" and val in _AMBIGUOUS_LONE:
            return None
        if kind == "m":  # lone হাজার/লাখ is often approximate ("thousands")
            return None
    if "s" not in kinds:  # pure multiplier run: approximate, not a concrete number
        return None
    total = 0
    last: int | None = None
    for kind, val in run:
        if kind == "m":
            total += (last if last is not None else 1) * val
            last = None
        else:
            last = val
    return total + (last or 0)


def word_numbers(text: str) -> list[int]:
    """Values of Bengali number-word expressions found in text."""
    out: list[int] = []
    run: list[tuple[str, int]] = []
    for tok in _TOKEN.findall(text):
        v = _token_value(tok)
        if v is None:
            if run:
                ev = _eval_run(run)
                if ev is not None:
                    out.append(ev)
                run = []
        else:
            run.append(v)
    if run:
        ev = _eval_run(run)
        if ev is not None:
            out.append(ev)
    return out


def numbers(text: str) -> list[int]:
    """Sorted multiset of digit and Bengali number-word values in text."""
    return sorted(digit_numbers(text) + word_numbers(text))
