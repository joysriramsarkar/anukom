"""Tests for normalization and pair filters."""

from anukom.data.clean import FilterConfig, filter_pair
from anukom.data.entities import entity_ok, number_signature
from anukom.data.normalize import (
    bengali_ratio,
    normalize_text,
    word_count,
)


def test_nfc_and_whitespace():
    assert normalize_text("  আমি   ভালো\u00a0আছি  ") == "আমি ভালো আছি"


def test_bengali_digits_to_ascii():
    assert normalize_text("২০২৬ সালে", digits="ascii") == "2026 সালে"


def test_danda_normalization():
    assert normalize_text("তিনি এলেন||") == "তিনি এলেন।"


def test_word_count_bengali():
    assert word_count("আমি বাংলায় গান গাই") == 4


def test_bengali_ratio():
    assert bengali_ratio("আমি ভালো আছি") > 0.9
    assert bengali_ratio("I am fine") < 0.1


def test_number_signature_equivalence():
    assert number_signature("৫০,০০০ ডলার") == number_signature("50,000 ডলার")


def test_entity_ok_and_mismatch():
    assert entity_ok("Salary 2026: $50,000", "বেতন ২০২৬: ৫০,০০০ ডলার")[0]
    ok, reason = entity_ok("Salary 2026", "বেতন ২০২৫")
    assert not ok
    assert reason.startswith("number_mismatch")


def test_filter_good_pair():
    ok, reason = filter_pair("I am fine.", "আমি ভালো আছি।")
    assert ok, reason


def test_filter_rejects_latin_target():
    ok, reason = filter_pair("I am fine.", "I am fine.")
    assert not ok
    assert reason == "copy"


def test_filter_rejects_ratio():
    cfg = FilterConfig(max_ratio=1.2)
    ok, reason = filter_pair("Hello.", "হ্যালো। " * 20, cfg=cfg)
    assert not ok
    assert reason in {"length_ratio_high", "too_many_words"}


def test_filter_accepts_short_cjk_pair():
    ok, reason = filter_pair("这是一个测试句子。", "এটি একটি পরীক্ষামূলক বাক্য।", src_lang="zh")
    assert ok, reason
