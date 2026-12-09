#!/usr/bin/env python3
"""Turn wikiextractor JSON output into clean Bengali monolingual sentences."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anukom.data.normalize import bengali_ratio, normalize_text, word_count

ROOT = Path(__file__).resolve().parents[1]
SENT_SPLIT = re.compile(r"(?<=[।!?])\s+|\n+")
WIKI_MARKUP = re.compile(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]|\{\{[^}]*\}\}|<[^>]+>|'{2,}")


def clean_doc(text: str) -> str:
    def repl(m: re.Match) -> str:
        return m.group(1) or ""

    text = WIKI_MARKUP.sub(repl, text)
    text = html.unescape(text)
    return normalize_text(text, strip_html=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/interim/wiki_extracted")
    ap.add_argument("--out", default="data/interim/mono/bnwiki.jsonl")
    ap.add_argument("--max-sentences", type=int, default=0)
    ap.add_argument("--min-words", type=int, default=4)
    ap.add_argument("--max-words", type=int, default=60)
    args = ap.parse_args()

    files = sorted((ROOT / args.input).glob("**/wiki_*"))
    if not files:
        raise SystemExit(f"no wiki_* files under {args.input}")

    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    reasons: Counter[str] = Counter()
    seen: set[str] = set()
    kept = 0
    docs = 0

    with out_path.open("wb") as f:
        import orjson

        for path in files:
            print(f"{path}…", flush=True)
            with path.open(encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        doc = json.loads(line)
                    except json.JSONDecodeError:
                        reasons["bad_json"] += 1
                        continue
                    docs += 1
                    text = clean_doc(doc.get("text", ""))
                    for sent in SENT_SPLIT.split(text):
                        sent = sent.strip()
                        if not sent:
                            continue
                        wc = word_count(sent)
                        if wc < args.min_words:
                            reasons["too_short"] += 1
                            continue
                        if wc > args.max_words:
                            reasons["too_long"] += 1
                            continue
                        if bengali_ratio(sent) < 0.85:
                            reasons["not_bengali"] += 1
                            continue
                        if "http" in sent or "www." in sent:
                            reasons["url"] += 1
                            continue
                        key = sent.casefold()
                        if key in seen:
                            reasons["duplicate"] += 1
                            continue
                        seen.add(key)
                        row = {
                            "id": f"bnwiki-{kept}",
                            "text": sent,
                            "src_lang": "bn",
                            "provenance": "bnwiki",
                            "license": "CC-BY-SA-4.0",
                            "license_tier": "sharealike",
                            "split": "train",
                        }
                        f.write(orjson.dumps(row, option=orjson.OPT_APPEND_NEWLINE))
                        kept += 1
                        if kept % 200_000 == 0:
                            print(f"  kept {kept:,}", flush=True)
                        if args.max_sentences and kept >= args.max_sentences:
                            break
                    if args.max_sentences and kept >= args.max_sentences:
                        break
            if args.max_sentences and kept >= args.max_sentences:
                break

    summary = {
        "docs": docs,
        "sentences": kept,
        "out": args.out,
        "rejected": dict(reasons.most_common()),
    }
    out_path.with_suffix(".summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nDONE {kept:,} sentences from {docs:,} docs -> {out_path}")
    print(json.dumps(summary["rejected"], ensure_ascii=False))


if __name__ == "__main__":
    main()
