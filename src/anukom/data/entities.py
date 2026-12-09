"""Entity / number preservation checks.

Translation must not silently change numbers, URLs, e-mails, percentages,
dates or units. These helpers produce compact signatures that can be compared
between source and target.
"""

from __future__ import annotations

import re
from collections import Counter

from .normalize import BN_DIGITS

URL_RE = re.compile(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+", re.IGNORECASE)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
HANDLE_RE = re.compile(r"(?<![\w@])@[A-Za-z0-9_]{2,}")
NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")


def ascii_digits(text: str) -> str:
    return text.translate(BN_DIGITS)


def _canon_number(token: str) -> str:
    # 50,000 -> 50000 ; 3.14 -> 3.14 ; 1,234.50 -> 1234.50
    if "," in token and "." in token:
        token = token.replace(",", "")
    elif "," in token:
        parts = token.split(",")
        if all(len(p) == 3 for p in parts[1:]):
            token = "".join(parts)
        else:
            token = token.replace(",", ".")
    return token.lstrip("0") or "0"


def number_signature(text: str) -> Counter:
    return Counter(_canon_number(t) for t in NUM_RE.findall(ascii_digits(text)))


def url_signature(text: str) -> set[str]:
    return {u.rstrip(".,;:!?।)") for u in URL_RE.findall(text)}


def email_signature(text: str) -> set[str]:
    return set(EMAIL_RE.findall(text))


def percent_count(text: str) -> int:
    return text.count("%") + text.count("％")


def entity_ok(src: str, tgt: str) -> tuple[bool, str]:
    src_nums, tgt_nums = number_signature(src), number_signature(tgt)
    if src_nums != tgt_nums:
        missing = src_nums - tgt_nums
        extra = tgt_nums - src_nums
        return False, f"number_mismatch missing={dict(missing)} extra={dict(extra)}"

    if not url_signature(src) <= url_signature(tgt):
        return False, "url_missing"

    if not email_signature(src) <= email_signature(tgt):
        return False, "email_missing"

    if percent_count(src) != percent_count(tgt):
        return False, "percent_mismatch"

    return True, "ok"
