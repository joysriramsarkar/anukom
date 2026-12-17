#!/usr/bin/env python3
"""Streaming deterministic pre-filter and cleaner for the 7.75M en-bn corpus.

Reads data/unified/by_language/en-bn/en_bn.jsonl line-by-line (low RAM),
applies safe deterministic repairs (whitespace, HTML entities, double danda,
stray '&', trailing metadata), and filters out obvious garbage (script leaks,
Latin-word leaks, extreme length ratios, number mismatches, duplicates)
before expensive LLM semantic verification.
"""
from __future__ import annotations

import argparse
import collections
import html
import json
import re
from pathlib import Path

from _bn_numbers import numbers as _numbers

DEFAULT_INPUT = Path("data/unified/by_language/en-bn/en_bn.jsonl")
DEFAULT_OUT_DIR = Path("data/unified/filtered/en-bn")
DEFAULT_REPORT = Path("data/unified/reports/en_bn_prefilter_summary.json")

BN = re.compile(r"[\u0980-\u09ff]")
FOREIGN_SCRIPTS = re.compile(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af\u0600-\u06ff\u0400-\u04ff\u0900-\u0963\u0966-\u097f\u0e00-\u0e7f]")

ALLOWED_LATIN = {
    "dna", "led", "gps", "ai", "pop", "sns", "os", "qr", "wi", "fi", "wifi", "wi-fi",
    "whatsapp", "facebook", "telegram", "youtube", "instagram", "linkedin", "tiktok",
    "twitter", "google", "microsoft", "apple", "android", "iphone", "usb", "pdf",
    "html", "http", "https", "api", "cpu", "gpu", "ram", "rom", "sms", "atm", "isbn",
    "nasa", "unesco", "unicef", "who", "url", "dvd", "cd", "3d", "4k", "5g", "it",
    "covid", "bbc", "fbi", "cia", "nato", "ibm", "pc", "tv", "fm", "am", "ok", "ip",
    "id", "kde", "ted", "msn", "yahoo", "utc", "gmt", "est", "ceo", "gdp", "hiv",
    "aids", "ph", "mp3", "mp4", "png", "jpg", "jpeg", "gif", "svg", "xml", "json",
    "css", "sql", "linux", "unix", "mac", "ios", "hd", "lcd", "ssd", "hdd", "lan",
    "wan", "gb", "mb", "kb", "tb", "ghz", "mhz", "km", "cm", "mm", "kg", "mg", "ml",
    "vs", "etc", "dj", "mc", "sim", "pin", "otp", "vip", "mvp", "fyi", "faq", "diy",
    "ufo", "eu", "un", "us", "uk", "ctrl", "alt", "shift", "tab", "esc", "del",
}


def ratio(s: str, pat: re.Pattern[str]) -> float:
    ns = "".join(s.split())
    return len(pat.findall(ns)) / max(len(ns), 1) if ns else 0.0


def extract_nums(s: str) -> list[str]:
    # digits (ASCII/Bengali/Unicode) plus Bengali number words (দুই, পঁচিশ, এক হাজার):
    # "2" ↔ "২" ↔ "দুই" compare equal; see scripts/_bn_numbers.py
    return [str(v) for v in _numbers(s)]


def clean_text(src: str, tgt: str) -> tuple[str, str, list[str]]:
    fixes = []
    s0, t0 = src, tgt
    src = re.sub(r"\s+", " ", src.replace("\r", " ").replace("\n", " ")).strip()
    tgt = re.sub(r"\s+", " ", tgt.replace("\r", " ").replace("\n", " ")).strip()
    if src != s0 or tgt != t0:
        fixes.append("whitespace")

    if "&" in tgt and re.search(r"&(?:quot|amp|lt|gt|apos|#\d+);", tgt):
        tgt = html.unescape(tgt)
        fixes.append("html_entity")

    if "৷।" in tgt or "।।" in tgt or "।৷" in tgt:
        tgt = re.sub(r"[।৷]{2,}", "।", tgt)
        fixes.append("double_danda")

    if "&" not in src and re.search(r"(?:^|\s)&(?:\s|$|[A-Za-z])", tgt):
        tgt = re.sub(r"(?:^|\s)&(?=\s|$)", " ", tgt).strip()
        tgt = re.sub(r"\s+", " ", tgt)
        fixes.append("stray_amp")

    if not re.search(r"\b(?:Name|Comment|GenericName)\b", src):
        t2 = re.sub(r"\s*\b(?:Name|Comment|GenericName)\s*$", "", tgt).strip()
        if t2 != tgt:
            tgt = t2
            fixes.append("trailing_metadata")

    return src, tgt, fixes


def check_reject(src: str, tgt: str) -> list[str]:
    reasons = []
    if len(src) < 2 or len(tgt) < 2:
        reasons.append("empty_or_too_short")
        return reasons
    if src.lower() == tgt.lower():
        reasons.append("identical_copy")
    if BN.search(src) or FOREIGN_SCRIPTS.search(src):
        reasons.append("foreign_script_in_source")
    if FOREIGN_SCRIPTS.search(tgt):
        reasons.append("foreign_script_in_target")
    if ratio(tgt, BN) < 0.45:
        reasons.append("low_bengali_script")
    bad_lat = [
        w for w in re.findall(r"[A-Za-z][A-Za-z0-9\-]{1,}", tgt)
        if w.lower().strip("-") not in ALLOWED_LATIN
    ]
    if len(bad_lat) >= 2 or (len(bad_lat) == 1 and len(tgt) < 40):
        reasons.append("latin_leak_target")
    if len(src) > 30 and len(tgt) < len(src) * 0.25:
        reasons.append("too_short_target")
    if len(tgt) > max(150, len(src) * 6):
        reasons.append("too_long_target")
    if extract_nums(src) != extract_nums(tgt):
        reasons.append("number_mismatch")
    return reasons


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    ap.add_argument("--limit", type=int, default=0, help="Optional row limit for testing")
    args = ap.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)

    clean_path = args.out_dir / "en_bn_clean_candidates.jsonl"
    rej_path = args.out_dir / "en_bn_auto_rejected.jsonl"

    seen = set()
    total = kept = rejected = repaired = 0
    fix_counts = collections.Counter()
    rej_counts = collections.Counter()

    with args.input.open(encoding="utf-8") as fin, \
         clean_path.open("w", encoding="utf-8") as f_clean, \
         rej_path.open("w", encoding="utf-8") as f_rej:
        for line in fin:
            if not line.strip():
                continue
            total += 1
            if args.limit and total > args.limit:
                total -= 1
                break
            r = json.loads(line)
            src, tgt, fixes = clean_text(r["source"], r["target"])
            if fixes:
                repaired += 1
                for fx in fixes:
                    fix_counts[fx] += 1
            r["source"] = src
            r["target"] = tgt
            if fixes:
                r["auto_fixes"] = fixes

            key = (src, tgt)
            if key in seen:
                reasons = ["exact_duplicate"]
            else:
                seen.add(key)
                reasons = check_reject(src, tgt)

            if reasons:
                rejected += 1
                for rs in reasons:
                    rej_counts[rs] += 1
                r["auto_reject_reasons"] = reasons
                f_rej.write(json.dumps(r, ensure_ascii=False) + "\n")
            else:
                kept += 1
                f_clean.write(json.dumps(r, ensure_ascii=False) + "\n")

    summary = {
        "input": str(args.input),
        "total": total,
        "kept_clean_candidates": kept,
        "auto_rejected": rejected,
        "auto_repaired_rows": repaired,
        "fix_counts": dict(fix_counts.most_common()),
        "reject_reason_counts": dict(rej_counts.most_common()),
    }
    args.report.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
