#!/usr/bin/env python3
"""Merge per-chunk semantic verdicts into the curated Bengali-Japanese corpus.

Inputs:
  data/unified/curated/ja-bn/curated_ja_bn.jsonl
  data/unified/verification/verdicts/chunk_*.jsonl
  data/unified/verification/auto_flags.jsonl

Outputs:
  data/unified/curated/ja-bn/curated_ja_bn.jsonl                 (all rows + quality fields)
  data/unified/curated/ja-bn/by_quality/very_good/curated_ja_bn.jsonl
  data/unified/curated/ja-bn/by_quality/medium/curated_ja_bn.jsonl
  data/unified/curated/ja-bn/by_quality/rejected/curated_ja_bn.jsonl
  data/unified/reports/curated_verification_report.md
  data/unified/reports/curated_verification_summary.json
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path

ROOT = Path(".")
CURATED = ROOT / "data/unified/curated/ja-bn/curated_ja_bn.jsonl"
VERDICT_DIR = ROOT / "data/unified/verification/verdicts"
AUTO_FLAGS = ROOT / "data/unified/verification/auto_flags.jsonl"
REPORTS = ROOT / "data/unified/reports"
QUALITIES = ("very_good", "medium", "rejected")

# Latin tokens that are normal established loanwords/acronyms in Bengali or Japanese.
ALLOWED_LATIN = {
    "dna", "led", "gps", "ai", "pop", "sns", "os", "qr", "wi", "fi", "wifi", "wi-fi",
    "whatsapp", "facebook", "telegram", "youtube", "instagram", "linkedin",
    "tiktok", "reddit", "pinterest", "discord", "snapchat", "threads", "line",
    "twitter", "google", "microsoft", "apple", "android", "iphone", "usb",
    "pdf", "html", "http", "https", "api", "cpu", "gpu", "ram", "rom", "sms",
    "atm", "isbn", "nasa", "unesco", "unicef", "who", "url", "dvd", "cd",
    "3d", "4k", "5g", "it", "covid", "j-pop", "jpop", "mtv", "nhk", "cnn",
    "arpanet", "eu", "wifi",
}
HARD_SCRIPT_FLAGS = {
    "foreign_hangul", "foreign_arabic", "foreign_cyrillic", "foreign_devanagari",
    "foreign_thai", "foreign_greek", "foreign_hebrew", "cjk_in_bn",
    "bengali_in_ja", "low_bn_script", "low_ja_script",
}


def load_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]


def main() -> None:
    rows = load_jsonl(CURATED)
    by_id = {r["id"]: r for r in rows}
    verdicts: dict[int, dict] = {}
    chunk_summaries = []
    for p in sorted(VERDICT_DIR.glob("chunk_*.jsonl")):
        vrows = load_jsonl(p)
        c = collections.Counter(r.get("quality") for r in vrows)
        chunk_summaries.append({"chunk": p.name, "n": len(vrows), "counts": dict(c)})
        for v in vrows:
            vid = v.get("id")
            if vid in verdicts:
                raise SystemExit(f"duplicate id {vid} in {p}")
            if vid not in by_id:
                raise SystemExit(f"unknown id {vid} in {p}")
            if v.get("quality") not in QUALITIES:
                raise SystemExit(f"bad quality {v.get('quality')} in {p} id {vid}")
            verdicts[vid] = v

    missing = sorted(set(by_id) - set(verdicts))
    if missing:
        raise SystemExit(f"missing verdicts for {len(missing)} ids: {missing[:20]}")

    # deterministic hard contamination flags -> always rejected
    flags_by_id = {}
    if AUTO_FLAGS.exists():
        for fl in load_jsonl(AUTO_FLAGS):
            flags_by_id[fl["id"]] = fl["flags"]

    overrides = []
    punctuation_downgrades = []
    latin_tokens_re = re.compile(r"[A-Za-z][A-Za-z\-]{1,}")
    for r in rows:
        vid = r["id"]
        v = verdicts[vid]
        quality = v["quality"]
        reason = v.get("reason", "")
        issues = v.get("issues", []) or []
        auto_flags = set(flags_by_id.get(vid, []))
        hard = sorted(auto_flags & HARD_SCRIPT_FLAGS)
        # Latin leaks are checked with an allowlist of established acronyms/product names.
        bad_latin = []
        for side in ("bn", "ja"):
            for w in latin_tokens_re.findall(r[side]):
                key = w.lower().strip("-")
                if key not in ALLOWED_LATIN:
                    bad_latin.append(f"{side}:{w}")
        # Bengali danda (।) inside Japanese side is wrong punctuation; meaning intact,
        # so only downgrade very_good -> medium (never upgrade/reject by itself).
        ja_has_bn_danda = "।" in r["ja"]
        if hard or bad_latin:
            if quality != "rejected":
                overrides.append({
                    "id": vid, "from": quality, "to": "rejected",
                    "flags": sorted(set(hard) | ({"bad_latin"} if bad_latin else set())),
                    "bad_latin": bad_latin,
                    "reason": reason,
                })
                quality = "rejected"
                if hard:
                    reason = f"[auto-hard-flag: {','.join(hard)}] " + reason
                if bad_latin:
                    reason = f"[auto-latin-leak: {', '.join(bad_latin)}] " + reason
                issues = sorted(set(issues) | set(hard) | ({"latin_leak"} if bad_latin else set()))
            else:
                issues = sorted(set(issues) | set(hard) | ({"latin_leak"} if bad_latin else set()))
        elif ja_has_bn_danda and quality == "very_good":
            punctuation_downgrades.append({"id": vid, "from": quality, "to": "medium"})
            quality = "medium"
            reason = "Japanese side ends with Bengali danda '।' instead of Japanese '。' (minor punctuation contamination). " + reason
            issues = sorted(set(issues) | {"punctuation", "foreign_script"})
        elif ja_has_bn_danda and quality == "medium" and "punctuation" not in issues:
            # keep medium; record the concrete punctuation issue for consistency
            issues = sorted(set(issues) | {"punctuation"})
        r["quality"] = quality
        r["quality_reason"] = reason
        r["quality_issues"] = issues
        r["quality_auto_flags"] = sorted(auto_flags)

    # write all rows with new fields (atomic-ish temp then replace)
    tmp = CURATED.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    tmp.replace(CURATED)

    by_q = {q: [r for r in rows if r["quality"] == q] for q in QUALITIES}
    for q in QUALITIES:
        d = ROOT / f"data/unified/curated/ja-bn/by_quality/{q}"
        d.mkdir(parents=True, exist_ok=True)
        with (d / "curated_ja_bn.jsonl").open("w", encoding="utf-8") as f:
            for r in by_q[q]:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # summary by source_file / category
    src_counts = {}
    for q in QUALITIES:
        c = collections.Counter(r["source_file"] for r in by_q[q])
        src_counts[q] = dict(c)
    total = len(rows)
    counts = {q: len(by_q[q]) for q in QUALITIES}
    issue_counts = collections.Counter(
        i for r in rows for i in (r.get("quality_issues") or [])
    )
    summary = {
        "total": total,
        "counts": counts,
        "percent": {q: round(counts[q] / total * 100, 2) for q in QUALITIES},
        "by_source_file": src_counts,
        "auto_flag_overrides_to_rejected": len(overrides),
        "override_details": overrides,
        "punctuation_downgrades_to_medium": len(punctuation_downgrades),
        "chunk_summaries": chunk_summaries,
        "top_issues": dict(issue_counts.most_common(30)),
    }
    (REPORTS / "curated_verification_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    L = [
        "# Curated Bengali–Japanese corpus — semantic verification report",
        "",
        f"- Total canonical pairs verified one-by-one: **{total:,}**",
        f"- Categories: **very_good {counts['very_good']:,}** ({summary['percent']['very_good']}%), "
        f"**medium {counts['medium']:,}** ({summary['percent']['medium']}%), "
        f"**rejected {counts['rejected']:,}** ({summary['percent']['rejected']}%)",
        f"- Input files merged: curated v2 (1,482) + 9 new batches (1,999 unique pairs; 2 exact duplicates skipped; 100 original-ID collisions resolved with fresh canonical IDs).",
        "",
        "## Outputs",
        "",
        "- All rows with verification fields: `data/unified/curated/ja-bn/curated_ja_bn.jsonl`",
        "- Category folders: `data/unified/curated/ja-bn/by_quality/{very_good,medium,rejected}/curated_ja_bn.jsonl`",
        "- Machine summary: `data/unified/reports/curated_verification_summary.json`",
        "",
        "## Method",
        "",
        "- Each pair was judged individually in 24 chunks (150 pairs/chunk, last chunk 31) against strict semantic rubric:",
        "  `very_good` = full meaning preserved, fluent natural Bengali, no omission/addition/error;",
        "  `medium` = core meaning preserved but minor non-fatal nuance/fluency/register issues;",
        "  `rejected` = meaning changed/mistranslated, wrong number/name/negation, significant omission/addition,",
        "  unreadable, repetition, or foreign-script/word contamination.",
        "- Deterministic QA checks (`scripts/auto_qa_curated.py`) independently flagged script, foreign-language,",
        "  number-glyph, length-ratio, quote-balance, whitespace, and duplicate anomalies.",
        f"- {len(overrides)} rows with hard foreign-script/word contamination were standardized to `rejected` (details in summary JSON);",
        f"  {len(punctuation_downgrades)} rows whose Japanese side ends with Bengali danda `।` instead of `。` were standardized from `very_good` to `medium`.",
        "",
        "## Counts by source file",
        "",
        "| Source file | Total | very_good | medium | rejected |",
        "|---|---:|---:|---:|---:|",
    ]
    srcs = sorted({r["source_file"] for r in rows})
    for s in srcs:
        sub = [r for r in rows if r["source_file"] == s]
        c = collections.Counter(r["quality"] for r in sub)
        L.append(f"| `{s}` | {len(sub)} | {c['very_good']} | {c['medium']} | {c['rejected']} |")
    L += ["", "## Top verification issues", "", "| issue | count |", "|---|---:|"]
    for k, v in issue_counts.most_common(25):
        L.append(f"| `{k}` | {v} |")
    L += ["", "## Rejected examples (first 25)", ""]
    for r in by_q["rejected"][:25]:
        L.append(f"- id {r['id']} (`{r['source_file']}`, orig {r.get('orig_id')}): {r['quality_reason']}")
    (REPORTS / "curated_verification_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    manifest_path = REPORTS / "consolidation_manifest.json"
    if manifest_path.exists():
        man = json.loads(manifest_path.read_text(encoding="utf-8"))
        man["semantic_verification"] = {
            "scope": "data/unified/curated/ja-bn/curated_ja_bn.jsonl (all curated bn-ja pairs)",
            "counts": counts,
            "percent": summary["percent"],
            "report": "data/unified/reports/curated_verification_report.md",
            "summary": "data/unified/reports/curated_verification_summary.json",
            "categories": {
                q: f"data/unified/curated/ja-bn/by_quality/{q}/curated_ja_bn.jsonl"
                for q in QUALITIES
            },
            "large_corpora_note": (
                "The 7,810,947 canonical big-corpus pairs retain deterministic cleaning + dedup; "
                "they were not individually LLM/human semantically re-labeled in this pass."
            ),
        }
        manifest_path.write_text(
            json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps({k: summary[k] for k in ("total", "counts", "percent", "auto_flag_overrides_to_rejected")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
