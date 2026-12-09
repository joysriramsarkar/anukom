"""Tests for deduplication and evaluation decontamination."""

from anukom.data.decontaminate import Decontaminator, ngrams
from anukom.data.dedup import dedupe, pair_hash


def test_pair_hash_stable():
    assert pair_hash("a", "খ") == pair_hash(" a ", "খ ")


def test_dedupe_exact_pairs():
    rows = [
        {"source": "Hello", "target": "হ্যালো"},
        {"source": "Hello", "target": "হ্যালো"},
        {"source": "Bye", "target": "বিদায়"},
    ]
    out = list(dedupe(rows))
    assert len(out) == 2


def test_decontaminate_13gram():
    text = "one two three four five six seven eight nine ten eleven twelve thirteen"
    dec = Decontaminator([text])
    assert dec.is_contaminated(text)
    assert dec.is_clean("completely different words that do not overlap at all here now")


def test_ngrams_short_text():
    assert ngrams("short text", 13) == set()
