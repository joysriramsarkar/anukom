#!/usr/bin/env python3
"""Build the license-clean SFT mix for the release-track adapter.

Input is the audited release mix (Anuvaad/ALT CC-BY-4.0 + WikiMatrix
CC-BY-SA-4.0). The script:

* NFC-normalizes text and recomposes Bengali nukta letters;
* drops empty/identical pairs, too-short rows, and non-Bengali targets;
* exact-dedupes and removes ambiguous sources (same source, >1 target);
* removes exact source overlap with FLORES+/IN22 evaluation sets;
* writes a deterministic, language-stratified train/dev split.

The output keeps per-row ``license``, ``license_tier``, ``corpus`` and
``provenance`` so downstream model cards can attribute every source.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import random
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "kaggle" / "data-release-clean" / "train_release_clean_mix.jsonl"
DEFAULT_OUT = ROOT / "data" / "sft_release_clean_v1.jsonl"
DEFAULT_DEV = ROOT / "data" / "sft_release_clean_v1.dev.jsonl"
DEFAULT_SUMMARY = ROOT / "reports" / "sft_release_clean_v1_summary.json"

BN_RE = re.compile(r"[\u0980-\u09FF]")
WS_RE = re.compile(r"\s+")


def normalize(text: object) -> tuple[str, int]:
    """NFC + precomposed Bengali letters; return (text, replacements)."""
    raw = str(text or "")
    t = unicodedata.normalize("NFC", raw).strip()
    replacements = 0
    for old, new in (
        ("\u09a1\u09bc", "\u09dc"),  # ড + nukta -> ড়
        ("\u09a2\u09bc", "\u09dd"),  # ঢ + nukta -> ঢ়
        ("\u09af\u09bc", "\u09df"),  # য + nukta -> য়
    ):
        replacements += t.count(old)
        t = t.replace(old, new)
    t = WS_RE.sub(" ", t)
    return t, replacements


def bengali_ratio(text: str) -> float:
    stripped = re.sub(r"\s", "", text)
    if not stripped:
        return 0.0
    return len(BN_RE.findall(stripped)) / len(stripped)


def load_eval_sources() -> set[str]:
    """Exact normalized source strings from FLORES+ dev/devtest and IN22."""
    sources: set[str] = set()
    for lang in ("en", "ja", "zh", "ko"):
        for name in (f"flores200_{lang}_dev.jsonl", f"flores200_{lang}_devtest.jsonl"):
            path = ROOT / "data" / "eval" / name
            if not path.exists():
                continue
            with path.open(encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        row = json.loads(line)
                        sources.add(normalize(row.get("source", ""))[0])
    for name in ("in22_gen.jsonl", "in22_conv.jsonl"):
        path = ROOT / "data" / "eval" / name
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    row = json.loads(line)
                    sources.add(normalize(row.get("source", ""))[0])
    return sources


def stable_key(row: dict) -> str:
    raw = f"{row.get('id', '')}\x1f{row.get('src_lang', '')}\x1f{row.get('source', '')}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--dev-out", type=Path, default=DEFAULT_DEV)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--dev-frac", type=float, default=0.02)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--min-src-chars", type=int, default=8)
    parser.add_argument("--min-tgt-chars", type=int, default=8)
    parser.add_argument("--max-src-chars", type=int, default=800)
    parser.add_argument("--max-tgt-chars", type=int, default=1200)
    parser.add_argument("--min-bn-ratio", type=float, default=0.35)
    args = parser.parse_args()

    rows: list[dict] = []
    dropped = collections.Counter()
    nfc_replacements = 0
    n_input = 0
    with args.input.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            n_input += 1
            raw = json.loads(line)
            src, s_rep = normalize(raw.get("source", ""))
            tgt, t_rep = normalize(raw.get("target", ""))
            nfc_replacements += s_rep + t_rep
            lang = str(raw.get("src_lang", "")).strip()
            if lang not in {"en", "ja", "zh", "ko"}:
                dropped["unsupported_lang"] += 1
                continue
            if not src or not tgt:
                dropped["empty"] += 1
                continue
            if src == tgt:
                dropped["identical"] += 1
                continue
            if len(src) < args.min_src_chars:
                dropped["short_source"] += 1
                continue
            if len(tgt) < args.min_tgt_chars:
                dropped["short_target"] += 1
                continue
            if len(src) > args.max_src_chars or len(tgt) > args.max_tgt_chars:
                dropped["too_long"] += 1
                continue
            if bengali_ratio(tgt) < args.min_bn_ratio:
                dropped["low_bengali"] += 1
                continue
            rows.append(
                {
                    "id": raw.get("id", ""),
                    "src_lang": lang,
                    "tgt_lang": "bn",
                    "source": src,
                    "target": tgt,
                    "domain": raw.get("domain", ""),
                    "style": raw.get("style", ""),
                    "provenance": raw.get("provenance", ""),
                    "license": raw.get("license", ""),
                    "license_tier": raw.get("license_tier", ""),
                    "corpus": raw.get("corpus", ""),
                    "_stable": stable_key(raw),
                }
            )

    # Exact pair dedup.
    seen_pairs: set[tuple[str, str, str]] = set()
    unique: list[dict] = []
    for row in rows:
        key = (row["src_lang"], row["source"], row["target"])
        if key in seen_pairs:
            dropped["exact_duplicate_pair"] += 1
            continue
        seen_pairs.add(key)
        unique.append(row)

    # Drop every row whose source has more than one distinct target.
    targets_by_source: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    for row in unique:
        targets_by_source[(row["src_lang"], row["source"])].add(row["target"])
    ambiguous = {k for k, v in targets_by_source.items() if len(v) > 1}
    if ambiguous:
        kept: list[dict] = []
        for row in unique:
            if (row["src_lang"], row["source"]) in ambiguous:
                dropped["ambiguous_source"] += 1
            else:
                kept.append(row)
        unique = kept

    # Evaluation decontamination (exact source match).
    eval_sources = load_eval_sources()
    decontaminated: list[dict] = []
    for row in unique:
        if row["source"] in eval_sources:
            dropped["eval_overlap"] += 1
            continue
        decontaminated.append(row)
    unique = decontaminated

    # Deterministic, language-stratified split.
    rng = random.Random(args.seed)
    by_lang: dict[str, list[dict]] = collections.defaultdict(list)
    for row in unique:
        by_lang[row["src_lang"]].append(row)
    train: list[dict] = []
    dev: list[dict] = []
    for lang in sorted(by_lang):
        group = sorted(by_lang[lang], key=lambda r: r["_stable"])
        n_dev = max(1, round(len(group) * args.dev_frac))
        dev_indices = set(rng.sample(range(len(group)), n_dev))
        for idx, row in enumerate(group):
            row = dict(row)
            row.pop("_stable", None)
            if idx in dev_indices:
                row["split"] = "dev"
                dev.append(row)
            else:
                row["split"] = "train"
                train.append(row)
    rng.shuffle(train)
    rng.shuffle(dev)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as fh:
        for row in train:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    with args.dev_out.open("w", encoding="utf-8", newline="\n") as fh:
        for row in dev:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    def counts(rows_: list[dict]) -> dict:
        return {
            "total": len(rows_),
            "by_lang": dict(collections.Counter(r["src_lang"] for r in rows_)),
            "by_license": dict(collections.Counter(r["license"] for r in rows_)),
            "by_corpus": dict(collections.Counter(r["corpus"] for r in rows_)),
        }

    summary = {
        "input": str(args.input),
        "out": str(args.out),
        "dev_out": str(args.dev_out),
        "seed": args.seed,
        "dev_frac": args.dev_frac,
        "input_rows": n_input,
        "kept_rows": len(unique),
        "train": counts(train),
        "dev": counts(dev),
        "dropped": dict(dropped),
        "nfc_replacements": nfc_replacements,
        "eval_sources": len(eval_sources),
        "license_note": (
            "All rows are Anuvaad/ALT CC-BY-4.0 or WikiMatrix CC-BY-SA-4.0; "
            "retain ATTRIBUTION.md and upstream notices when redistributing."
        ),
    }
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
