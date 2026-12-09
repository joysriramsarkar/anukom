"""Deduplication helpers."""

from __future__ import annotations

import hashlib
from typing import Iterable, Iterator


def pair_hash(src: str, tgt: str) -> int:
    h = hashlib.blake2b(digest_size=8)
    h.update(src.strip().casefold().encode("utf-8"))
    h.update(b"\x00")
    h.update(tgt.strip().casefold().encode("utf-8"))
    return int.from_bytes(h.digest(), "big")


def dedupe(rows: Iterable[dict], *, src_key: str = "source", tgt_key: str = "target") -> Iterator[dict]:
    """Yield rows with exact duplicate source+target pairs removed."""
    seen: set[int] = set()
    for row in rows:
        key = pair_hash(row[src_key], row[tgt_key])
        if key in seen:
            continue
        seen.add(key)
        yield row
