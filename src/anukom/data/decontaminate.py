"""Evaluation-set decontamination via 13-gram overlap."""

from __future__ import annotations

from typing import Iterable

from .normalize import words


def ngrams(text: str, n: int = 13) -> set[tuple[str, ...]]:
    ws = [w.casefold() for w in words(text)]
    if len(ws) < n:
        return set()
    return {tuple(ws[i : i + n]) for i in range(len(ws) - n + 1)}


class Decontaminator:
    def __init__(self, eval_texts: Iterable[str], n: int = 13):
        self.n = n
        self.index: set[tuple[str, ...]] = set()
        for text in eval_texts:
            self.index.update(ngrams(text, n))

    def is_contaminated(self, text: str) -> bool:
        if not self.index:
            return False
        return bool(ngrams(text, self.n) & self.index)

    def is_clean(self, text: str) -> bool:
        return not self.is_contaminated(text)
