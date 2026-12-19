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
# CJK magnitude markers common in JA/ZH source text.
_CJK_MUL = {"万": 10_000, "萬": 10_000, "億": 100_000_000, "亿": 100_000_000, "兆": 1_000_000_000_000}
_CJK_NUM_RE = re.compile(r"(\d+(?:[.,]\d+)*)\s*(万|萬|億|亿|兆)")


def _expand_cjk_multipliers(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        n = float(m.group(1).replace(",", ""))
        val = n * _CJK_MUL[m.group(2)]
        return str(int(val)) if val.is_integer() else str(val)

    return _CJK_NUM_RE.sub(repl, text)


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


_MAG_WORDS = {
    "million": 1_000_000,
    "billion": 1_000_000_000,
    "trillion": 1_000_000_000_000,
    "লক্ষ": 100_000,
    "লাখ": 100_000,
    "কোটি": 10_000_000,
    "মিলিয়ন": 1_000_000,
    "মিলিয়ন": 1_000_000,
    "বিলিয়ন": 1_000_000_000,
    "বিলিয়ন": 1_000_000_000,
}


def _magnitude_word_values(text: str) -> Counter:
    # Capture forms like "one million", "এক মিলিয়ন", "10 million", "১০ লক্ষ".
    found: Counter = Counter()
    lower = ascii_digits(text).lower()
    for word, val in _MAG_WORDS.items():
        # number + magnitude word (e.g. 10 million / ১০ লাখ)
        for m in re.finditer(rf"(\d+(?:[.,]\d+)*)\s+{re.escape(word)}", lower):
            found[_canon_number(str(int(float(m.group(1).replace(',', '')) * val)))] += 1
        # verbal form: "এক মিলিয়ন" / "one million"
        for _ in re.finditer(rf"\b(?:one|a|an|এক|একটি)\s+{re.escape(word)}\b", lower):
            found[_canon_number(str(val))] += 1
    return found


def number_signature(text: str) -> Counter:
    norm = _expand_cjk_multipliers(ascii_digits(text))
    return Counter(_canon_number(t) for t in NUM_RE.findall(norm))


def url_signature(text: str) -> set[str]:
    return {u.rstrip(".,;:!?।)") for u in URL_RE.findall(text)}


def email_signature(text: str) -> set[str]:
    return set(EMAIL_RE.findall(text))


def percent_count(text: str) -> int:
    return text.count("%") + text.count("％")


def _explained_by_magnitude_words(missing: Counter, extra: Counter, src: str, tgt: str) -> bool:
    # Allow cases like 100万 (expanded to 1000000) rendered as "এক মিলিয়ন" / "one million".
    if not missing and not extra:
        return True
    src_mag = _magnitude_word_values(src)
    tgt_mag = _magnitude_word_values(tgt)
    # A missing number is explained if target expresses it as a magnitude word.
    rem_missing = missing.copy()
    rem_extra = extra.copy()
    for val, n in missing.items():
        if tgt_mag.get(val, 0) > 0:
            rem_missing[val] -= min(n, rem_missing[val])
            if rem_missing[val] == 0:
                del rem_missing[val]
    # An extra number is explained if source expressed it as a magnitude word.
    for val, n in extra.items():
        if src_mag.get(val, 0) > 0:
            rem_extra[val] -= min(n, rem_extra[val])
            if rem_extra[val] == 0:
                del rem_extra[val]
    return not rem_missing and not rem_extra


def entity_ok(src: str, tgt: str) -> tuple[bool, str]:
    src_nums, tgt_nums = number_signature(src), number_signature(tgt)
    if src_nums != tgt_nums:
        missing = src_nums - tgt_nums
        extra = tgt_nums - src_nums
        if _explained_by_magnitude_words(missing, extra, src, tgt):
            return True, "ok"
        # Fallback: check Bengali number words (e.g. "2" -> "দুই", "1000" -> "এক হাজার").
        try:
            import sys
            from pathlib import Path
            scripts_dir = str(Path(__file__).resolve().parents[3] / "scripts")
            if scripts_dir not in sys.path:
                sys.path.insert(0, scripts_dir)
            from _bn_numbers import word_numbers
            tgt_words = Counter(str(v) for v in word_numbers(tgt))
            src_words = Counter(str(v) for v in word_numbers(src))
            rem_missing = Counter({k: v - tgt_words.get(k, 0) for k, v in missing.items() if v > tgt_words.get(k, 0)})
            rem_extra = Counter({k: v - src_words.get(k, 0) for k, v in extra.items() if v > src_words.get(k, 0)})
            if not rem_missing and not rem_extra:
                return True, "ok"
        except Exception:
            pass
        return False, f"number_mismatch missing={dict(missing)} extra={dict(extra)}"

    if not url_signature(src) <= url_signature(tgt):
        return False, "url_missing"

    if not email_signature(src) <= email_signature(tgt):
        return False, "email_missing"

    if percent_count(src) != percent_count(tgt):
        return False, "percent_mismatch"

    return True, "ok"
