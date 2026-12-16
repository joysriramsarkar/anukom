#!/usr/bin/env python3
"""Deterministic QA flags for the CJK→Bengali canonical corpora (diagnostic)."""
from __future__ import annotations

import collections
import json
import re
import statistics
from pathlib import Path

FILES = {
    "ja": Path("data/unified/by_language/ja-bn/ja_bn.jsonl"),
    "ko": Path("data/unified/by_language/ko-bn/ko_bn.jsonl"),
    "zh": Path("data/unified/by_language/zh-bn/zh_bn.jsonl"),
}
OUT_DIR = Path("data/unified/verification_large/cjk")

BN = re.compile(r"[\u0980-\u09ff]")
KANA = re.compile(r"[\u3040-\u30ff]")
HAN = re.compile(r"[\u4e00-\u9fff]")
HANGUL = re.compile(r"[\uac00-\ud7af]")
FOREIGN = {
    "arabic": re.compile(r"[\u0600-\u06ff]"),
    "cyrillic": re.compile(r"[\u0400-\u04ff]"),
    "devanagari": re.compile(r"[\u0900-\u0963\u0966-\u097f]"),
    "thai": re.compile(r"[\u0e00-\u0e7f]"),
    "greek": re.compile(r"[\u0370-\u03ff]"),
    "hebrew": re.compile(r"[\u0590-\u05ff]"),
}
BN_DIG = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def ratio(s: str, pat: re.Pattern[str]) -> float:
    ns = "".join(s.split())
    return len(pat.findall(ns)) / max(len(ns), 1) if ns else 0.0


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    flag_counts: collections.Counter[str] = collections.Counter()
    per_lang: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    n_rows = 0
    flags_fh = (OUT_DIR / "auto_flags.jsonl").open("w", encoding="utf-8")
    for lang, path in FILES.items():
        for line in path.open(encoding="utf-8"):
            if not line.strip():
                continue
            r = json.loads(line)
            n_rows += 1
            src, tgt = r["source"], r["target"]
            flags = []
            # source-side script sanity
            if lang == "ja":
                if ratio(src, KANA) < 0.05:
                    flags.append("low_ja_kana")
            elif lang == "ko":
                if ratio(src, HANGUL) < 0.20:
                    flags.append("low_ko_hangul")
            else:
                if ratio(src, HAN) < 0.10:
                    flags.append("low_zh_han")
            if BN.search(src):
                flags.append("bengali_in_source")
            for name, pat in FOREIGN.items():
                if pat.search(src) or pat.search(tgt):
                    flags.append(f"foreign_{name}")
            if lang in ("ja", "zh") and HANGUL.search(src):
                flags.append("hangul_in_source")
            if lang == "ko" and (KANA.search(src) or HAN.search(src)):
                flags.append("cjk_in_ko_source")
            if lang == "ja" and ratio(src, KANA) > 0.05 and HAN.search(tgt):
                # Han in ja source is normal; this branch only flags target below
                pass
            if lang == "zh" and KANA.search(src):
                flags.append("kana_in_zh_source")
            # target-side contamination
            if HAN.search(tgt) or KANA.search(tgt):
                flags.append("cjk_in_target")
            if HANGUL.search(tgt):
                flags.append("hangul_in_target")
            if ratio(tgt, BN) < 0.50:
                flags.append("low_bengali_script")
            if re.search(r"[A-Za-z]{3,}", tgt):
                flags.append("latin_words_target")
            if re.search(r"[A-Za-z]{3,}", src):
                flags.append("latin_words_source")
            if "\n" in src or "\n" in tgt or "\r" in src or "\r" in tgt:
                flags.append("newline")
            if src != src.strip() or tgt != tgt.strip() or "  " in src or "  " in tgt:
                flags.append("extra_whitespace")
            bnums = sorted(int(t.translate(BN_DIG)) for t in re.findall(r"[0-9০-৯]+", tgt))
            snums = sorted(int(t) for t in re.findall(r"[0-9]+", src))
            if bnums != snums:
                flags.append("digit_number_mismatch")
            for a, b in [("「", "」"), ("『", "』"), ("“", "”"), ("(", ")"), ("（", "）")]:
                if src.count(a) != src.count(b) or tgt.count(a) != tgt.count(b):
                    flags.append("unbalanced_quotes")
                    break
            for f in flags:
                flag_counts[f] += 1
                per_lang[lang][f] += 1
            if flags:
                flags_fh.write(json.dumps({"id": r["id"], "src_lang": lang, "flags": flags}, ensure_ascii=False) + "\n")
    flags_fh.close()
    summary = {
        "rows": n_rows,
        "flag_counts": dict(flag_counts),
        "by_lang": {k: dict(v) for k, v in per_lang.items()},
    }
    (OUT_DIR / "auto_checks_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
