"""Parallel quality-cleaning pipeline for all large Anukom datasets.

Applies fast, deterministic linguistic, structural, script, entity, and
garbled-Bengali filters across all large interim/processed JSONL files,
writing *_clean.jsonl outputs alongside detailed rejection summaries.
"""

from __future__ import annotations

import json
import multiprocessing as mp
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path("src").resolve()))
from anukom.data.entities import entity_ok  # noqa: E402
from anukom.data.normalize import (  # noqa: E402
    bengali_ratio,
    char_count,
    has_repeated_ngram,
    latin_ratio,
    length_ratio,
    normalize_text,
    word_count,
)

# Garbled Bengali / markup patterns
STANDALONE_MATRA_RE = re.compile(r"(?:^|\s)[\u09BE-\u09CC\u09D7\u09CD]")
BENG_WORD_RE = re.compile(r"[\u0980-\u09FF]+")
CONS_RE = re.compile(r"[\u0995-\u09B9\u09DC-\u09DF]")
MATRA_RE = re.compile(r"[\u09BE-\u09CC\u09D7\u09CD]")
GARBAGE_RE = re.compile(r"https?://|<[^>]+>|&\w+;|\[%\d|%\d|\{\{|\}\}|^\^\s*[“\"「]")
CHAR_REPEAT_RE = re.compile(r"(.)\1{4,}")

ZH_RE = re.compile(r"[\u4e00-\u9fff]")
JA_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
KO_RE = re.compile(r"[\uac00-\ud7af]")


def _script_ratio(text: str, pattern: re.Pattern[str]) -> float:
    no_ws = "".join(text.split())
    if not no_ws:
        return 0.0
    return len(pattern.findall(no_ws)) / len(no_ws)


def _has_garbled_bengali(tgt: str) -> bool:
    if STANDALONE_MATRA_RE.search(tgt):
        return True
    words = BENG_WORD_RE.findall(tgt)
    if not words:
        return True
    avg_len = sum(len(w) for w in words) / len(words)
    if avg_len > 16.0:
        return True
    for w in words:
        n_cons = len(CONS_RE.findall(w))
        if n_cons >= 6 and len(MATRA_RE.findall(w)) == 0:
            return True
    return False


def check_record(line: str) -> tuple[bool, str, str | None, tuple[str, str] | None]:
    r = json.loads(line)
    sl = r.get("src_lang", "en")
    tl = r.get("tgt_lang", "bn")
    src = normalize_text(r.get("source", ""))
    tgt = normalize_text(r.get("target", ""))

    if not src or not tgt:
        return False, "empty", None, None
    if src.casefold() == tgt.casefold():
        return False, "copy", None, None

    if GARBAGE_RE.search(src) or GARBAGE_RE.search(tgt):
        return False, "html_url_placeholder", None, None

    # Drop noisy XLEnt entity-fragment alignments unless explicitly aligned
    corpus = r.get("corpus", "")
    if "XLEnt" in corpus and r.get("align_score") is None:
        return False, "xlent_unaligned", None, None

    # Word / char length bounds
    tw = word_count(tgt)
    if tw < 3 or tw > 100:
        return False, "tgt_word_count", None, None

    if sl in ("zh", "ja", "ko"):
        sc = char_count(src)
        if sc < 4 or sc > 400:
            return False, "src_cjk_chars", None, None
        ratio = length_ratio(src, tgt, src_lang="ja" if sl == "ko" else sl)
        if ratio < 0.8 or ratio > 3.5:
            return False, "cjk_length_ratio", None, None
        if sl == "zh" and _script_ratio(src, ZH_RE) < 0.50:
            return False, "src_not_zh", None, None
        if sl == "ja" and _script_ratio(src, JA_RE) < 0.50:
            return False, "src_not_ja", None, None
        if sl == "ko" and _script_ratio(src, KO_RE) < 0.50:
            return False, "src_not_ko", None, None
    else:
        sw = word_count(src)
        if sw < 3 or sw > 100:
            return False, "src_word_count", None, None
        ratio = length_ratio(src, tgt, src_lang=sl)
        if ratio < 0.5 or ratio > 2.0:
            return False, "en_length_ratio", None, None

    if tl == "bn":
        if bengali_ratio(tgt) < 0.75:
            return False, "target_not_bengali", None, None
        if latin_ratio(tgt) > 0.25:
            return False, "target_too_much_latin", None, None
        if _has_garbled_bengali(tgt):
            return False, "garbled_bengali", None, None

    if CHAR_REPEAT_RE.search(tgt) or has_repeated_ngram(tgt, n=3, max_count=3):
        return False, "repetition", None, None

    ok, reason = entity_ok(src, tgt)
    if not ok:
        return False, f"entity_{reason}", None, None

    r["source"] = src
    r["target"] = tgt
    return True, "ok", json.dumps(r, ensure_ascii=False), (src, tgt)


def clean_file(src_path: Path, dst_path: Path, pool: mp.pool.Pool) -> dict:
    reasons: Counter[str] = Counter()
    seen: set[tuple[str, str]] = set()
    total = 0
    kept = 0
    dups = 0

    with src_path.open("r", encoding="utf-8") as fin, dst_path.open("w", encoding="utf-8") as fout:
        batch: list[str] = []
        for line in fin:
            if not line.strip():
                continue
            batch.append(line)
            if len(batch) >= 20000:
                for ok, reason, out_line, key in pool.map(check_record, batch, chunksize=500):
                    total += 1
                    if not ok:
                        reasons[reason] += 1
                    elif key in seen:
                        dups += 1
                        reasons["duplicate"] += 1
                    else:
                        seen.add(key)  # type: ignore[arg-type]
                        fout.write(out_line + "\n")  # type: ignore[operator]
                        kept += 1
                batch.clear()
        if batch:
            for ok, reason, out_line, key in pool.map(check_record, batch, chunksize=500):
                total += 1
                if not ok:
                    reasons[reason] += 1
                elif key in seen:
                    dups += 1
                    reasons["duplicate"] += 1
                else:
                    seen.add(key)  # type: ignore[arg-type]
                    fout.write(out_line + "\n")  # type: ignore[operator]
                    kept += 1

    summary = {
        "input": str(src_path),
        "output": str(dst_path),
        "total": total,
        "kept": kept,
        "dropped": total - kept,
        "keep_pct": round(kept / total * 100, 2) if total else 0.0,
        "reasons": dict(reasons.most_common()),
    }
    print(
        f"{src_path.name}: {kept:,}/{total:,} kept ({summary['keep_pct']}%) | top drops: {reasons.most_common(4)}",
        flush=True,
    )
    return summary


def main() -> None:
    targets = [
        (Path("data/interim/bpcc_bn.jsonl"), Path("data/interim/bpcc_bn_clean.jsonl")),
        (Path("data/processed/train_100k_clean.jsonl"), Path("data/processed/train_100k_clean_v2.jsonl")),
        (Path("data/processed/train_v1_balanced.jsonl"), Path("data/processed/train_v1_balanced_clean.jsonl")),
        (Path("data/processed/release_v1_train.jsonl"), Path("data/processed/release_v1_train_clean.jsonl")),
        (Path("data/interim/samanantar_bn.jsonl"), Path("data/interim/samanantar_bn_clean.jsonl")),
        (Path("data/processed/research_v1_train.jsonl"), Path("data/processed/research_v1_train_clean.jsonl")),
    ]

    workers = min(16, mp.cpu_count())
    summaries = []
    with mp.Pool(workers) as pool:
        for src, dst in targets:
            if not src.exists():
                print(f"SKIP missing: {src}")
                continue
            summaries.append(clean_file(src, dst, pool))

    out_sum = Path("data/processed/large_cleaning_summary.json")
    out_sum.write_text(json.dumps(summaries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Wrote summary:", out_sum)


if __name__ == "__main__":
    main()
