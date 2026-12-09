#!/usr/bin/env python3
"""Summarize interim Anukom JSONL datasets into a markdown report."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anukom.data.dedup import pair_hash
from anukom.data.io import iter_jsonl
from anukom.data.normalize import length_ratio, word_count

ROOT = Path(__file__).resolve().parents[1]


def pct(values: list[int], p: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    k = max(0, min(len(values) - 1, int(round((len(values) - 1) * p))))
    return float(values[k])


def summarize(path: Path) -> dict:
    n = 0
    src_words: list[int] = []
    tgt_words: list[int] = []
    ratios: list[float] = []
    domains: Counter[str] = Counter()
    tiers: Counter[str] = Counter()
    licenses: Counter[str] = Counter()
    src_langs: Counter[str] = Counter()
    hashes: set[int] = set()
    dup = 0
    empty = 0
    for row in iter_jsonl(path):
        n += 1
        s, t = row.get("source", ""), row.get("target", "")
        if not s or not t:
            empty += 1
            continue
        sw, tw = word_count(s), word_count(t)
        src_words.append(sw)
        tgt_words.append(tw)
        ratios.append(length_ratio(s, t, src_lang=row.get("src_lang")))
        domains[row.get("domain", "—")] += 1
        tiers[row.get("license_tier", "—")] += 1
        licenses[row.get("license", "—")] += 1
        src_langs[row.get("src_lang", "—")] += 1
        h = pair_hash(s, t)
        if h in hashes:
            dup += 1
        else:
            hashes.add(h)
    return {
        "file": str(path.relative_to(ROOT)),
        "rows": n,
        "empty": empty,
        "duplicates": dup,
        "src_words_mean": round(statistics.fmean(src_words), 1) if src_words else 0,
        "tgt_words_mean": round(statistics.fmean(tgt_words), 1) if tgt_words else 0,
        "src_words_p95": pct(src_words, 0.95),
        "tgt_words_p95": pct(tgt_words, 0.95),
        "ratio_p50": round(pct([int(r * 100) for r in ratios], 0.50) / 100, 2),
        "ratio_p95": round(pct([int(r * 100) for r in ratios], 0.95) / 100, 2),
        "domains": dict(domains.most_common()),
        "license_tiers": dict(tiers.most_common()),
        "licenses": dict(licenses.most_common(5)),
        "src_langs": dict(src_langs.most_common()),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", default="data/interim/**/*.jsonl")
    ap.add_argument("--out", default="reports/data_v0.md")
    ap.add_argument("--json-out", default="reports/data_v0.json")
    args = ap.parse_args()

    files = sorted(ROOT.glob(args.glob))
    files = [f for f in files if f.stat().st_size > 0]
    print(f"{len(files)} files")
    rows = []
    for f in files:
        print(f"  {f}…", flush=True)
        rows.append(summarize(f))

    total = sum(r["rows"] for r in rows)
    (ROOT / args.json_out).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / args.json_out).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Anukom — Data v0 snapshot",
        "",
        f"Total rows: **{total:,}** across **{len(rows)}** files.",
        "",
        "| File | Rows | Src words (mean/p95) | Tgt words (mean/p95) | Ratio p50/p95 | Dup | Tier |",
        "|---|---:|---|---|---|---:|---|",
    ]
    for r in rows:
        tiers = ", ".join(f"{k}:{v:,}" for k, v in r["license_tiers"].items())
        lines.append(
            f"| `{r['file']}` | {r['rows']:,} | {r['src_words_mean']}/{r['src_words_p95']} | "
            f"{r['tgt_words_mean']}/{r['tgt_words_p95']} | {r['ratio_p50']}/{r['ratio_p95']} | "
            f"{r['duplicates']:,} | {tiers} |"
        )
    lines += ["", "## Domains", ""]
    for r in rows:
        lines.append(f"- `{r['file']}`: " + ", ".join(f"{k}={v:,}" for k, v in r["domains"].items()))
    lines += ["", "## Source languages", ""]
    for r in rows:
        lines.append(f"- `{r['file']}`: " + ", ".join(f"{k}={v:,}" for k, v in r["src_langs"].items()))
    lines += ["", "## Notes", "", "- Counts are from cleaned interim files; not yet the final training mix.",
              "- NC/unknown tiers must be filtered out of the Apache release mix."]
    (ROOT / args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{total:,} rows -> {args.out}")


if __name__ == "__main__":
    main()
