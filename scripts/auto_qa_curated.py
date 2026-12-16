#!/usr/bin/env python3
"""Deterministic QA checks for curated Bengali-Japanese pairs.

Reads data/unified/curated/ja-bn/curated_ja_bn.jsonl and writes:
  data/unified/verification/auto_flags.jsonl   (per-pair flags)
  data/unified/verification/auto_checks_summary.json
These checks are diagnostic only; they do not replace semantic review.
"""
from __future__ import annotations

import collections
import json
import re
import statistics
from pathlib import Path

SRC = Path("data/unified/curated/ja-bn/curated_ja_bn.jsonl")
OUT_DIR = Path("data/unified/verification")

JA_CHAR = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
BN_CHAR = re.compile(r"[\u0980-\u09ff]")
FOREIGN = {
    "hangul": re.compile(r"[\uac00-\ud7af]"),
    "arabic": re.compile(r"[\u0600-\u06ff]"),
    "cyrillic": re.compile(r"[\u0400-\u04ff]"),
    # exclude U+0964/U+0965 danda/double-danda (used in Bengali too)
    "devanagari": re.compile(r"[\u0900-\u0963\u0966-\u097f]"),
    "thai": re.compile(r"[\u0e00-\u0e7f]"),
    "greek": re.compile(r"[\u0370-\u03ff]"),
    "hebrew": re.compile(r"[\u0590-\u05ff]"),
}

BN_DIG = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def script_ratio(s: str, pat: re.Pattern[str]) -> float:
    ns = "".join(s.split())
    return len(pat.findall(ns)) / max(len(ns), 1) if ns else 0.0


def main() -> None:
    rows = [json.loads(l) for l in SRC.open(encoding="utf-8") if l.strip()]
    flags_out = []
    reason_counts: collections.Counter[str] = collections.Counter()
    for r in rows:
        bn, ja = r["bn"], r["ja"]
        flags = []
        if script_ratio(ja, JA_CHAR) < 0.30:
            flags.append("low_ja_script")
        if script_ratio(bn, BN_CHAR) < 0.50:
            flags.append("low_bn_script")
        for name, pat in FOREIGN.items():
            if pat.search(bn) or pat.search(ja):
                flags.append(f"foreign_{name}")
        if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", bn):
            flags.append("cjk_in_bn")
        if re.search(r"[\u0980-\u09ff]", ja):
            flags.append("bengali_in_ja")
        latin_bn = re.findall(r"[A-Za-z]{3,}", bn)
        latin_ja = re.findall(r"[A-Za-z]{3,}", ja)
        if latin_bn:
            flags.append("latin_words_bn")
        if any(w.lower() not in {"whatsapp", "facebook", "telegram", "youtube", "instagram",
                                 "linkedin", "tiktok", "reddit", "pinterest", "discord",
                                 "snapchat", "threads", "line", "dna", "led", "gps", "ai",
                                 "pop", "sns", "wi", "fi"} for w in latin_ja):
            flags.append("latin_words_ja")
        if "\n" in bn or "\n" in ja or "\r" in bn or "\r" in ja:
            flags.append("newline")
        if bn != bn.strip() or ja != ja.strip() or "  " in bn or "  " in ja:
            flags.append("extra_whitespace")
        ratio = len(ja) / max(len(bn), 1)
        if ratio < 0.30 or ratio > 0.90:
            flags.append("extreme_length_ratio")
        # digit-only number comparison
        bnums = sorted(int(t.translate(BN_DIG)) for t in re.findall(r"[0-9০-৯]+", bn))
        jnums = sorted(int(t) for t in re.findall(r"[0-9]+", ja))
        # canonical Japanese kanji numerals won't appear here; only digit glyphs differ often
        if bnums != jnums:
            flags.append("digit_number_mismatch")
        for a, b in [("「", "」"), ("『", "』"), ("“", "”"), ("(", ")"), ("（", "）")]:
            if ja.count(a) != ja.count(b) or bn.count(a) != bn.count(b):
                flags.append("unbalanced_quotes")
                break
        for f in flags:
            reason_counts[f] += 1
        if flags:
            flags_out.append({"id": r["id"], "flags": flags})

    # duplicates / near duplicate fields
    cb = collections.Counter(r["bn"] for r in rows)
    cj = collections.Counter(r["ja"] for r in rows)
    dup_bn = [k for k, v in cb.items() if v > 1]
    dup_ja = [k for k, v in cj.items() if v > 1]
    ratios = [len(r["ja"]) / max(len(r["bn"]), 1) for r in rows]

    with (OUT_DIR / "auto_flags.jsonl").open("w", encoding="utf-8") as f:
        for x in flags_out:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")

    summary = {
        "rows": len(rows),
        "flagged_rows": len(flags_out),
        "flag_counts": dict(reason_counts),
        "length_ratio_ja_bn": {
            "min": round(min(ratios), 4),
            "median": round(statistics.median(ratios), 4),
            "max": round(max(ratios), 4),
        },
        "duplicate_bn_values": len(dup_bn),
        "duplicate_ja_values": len(dup_ja),
        "duplicate_ja_ids": [r["id"] for r in rows if r["ja"] in set(dup_ja)],
    }
    (OUT_DIR / "auto_checks_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
