"""Tests for scripts/_bn_numbers.py (Bengali number-word normalization)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from _bn_numbers import numbers  # noqa: E402


def test_digits_and_bengali_digits_match() -> None:
    assert numbers("2") == numbers("২") == [2]


def test_number_words_match_digits() -> None:
    assert numbers("2") == numbers("দুই")
    assert numbers("3") == numbers("তিন")
    assert numbers("25") == numbers("পঁচিশ")


def test_compound_expressions() -> None:
    assert numbers("1000") == numbers("এক হাজার")
    assert numbers("100") == numbers("একশো")
    assert numbers("500") == numbers("পাঁচশো")
    assert numbers("1500") == numbers("এক হাজার পাঁচশো")


def test_thousands_separator() -> None:
    assert numbers("1,000") == numbers("এক হাজার")


def test_real_mismatch_still_detected() -> None:
    assert numbers("2") != numbers("তিন")
    assert numbers("5") != numbers("পাঁচ হাজার")


def test_ambiguous_words_ignored() -> None:
    # এক as the article "a", নয় as contracted "is not"
    assert numbers("একজন মানুষ") == []
    assert numbers("নয়") == []
    assert numbers("A man") == numbers("একজন মানুষ")


def test_approximate_multipliers_ignored() -> None:
    assert numbers("হাজার হাজার মানুষ") == []
    assert numbers("thousands of people") == numbers("হাজার হাজার মানুষ")


def test_foreign_digits() -> None:
    assert numbers("१२३") == [123]  # Devanagari digits via Unicode \d
