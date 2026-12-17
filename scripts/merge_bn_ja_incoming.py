#!/usr/bin/env python3
"""Merge the incoming Arena (Claude) bn-ja batch into the curated ja-bn pool.

Keeps the verified-only file untouched and writes a combined pool:

  data/unified/curated/ja-bn/curated_ja_bn_all.jsonl            (verified first, then incoming)
  data/unified/curated/ja-bn/incoming/arena_claude/by_quality/  per-quality splits
  data/unified/curated/ja-bn/incoming/arena_claude/merge_summary.json

Incoming rows get quality fields from whatever verdicts exist so far
(`verdicts/verdicts.jsonl`); rows without a verdict are labeled `unverified`.
"""
from __future__ import annotations

import collections
import json
from pathlib import Path

ROOT = Path(".")
CUR = ROOT / "data/unified/curated/ja-bn"
VERIFIED = CUR / "curated_ja_bn.jsonl"
INC_DIR = CUR / "incoming/arena_claude"
INCOMING = INC_DIR / "arena_claude_bn_ja.jsonl"
VERDICTS = INC_DIR / "verdicts/verdicts.jsonl"
OUT_ALL = CUR / "curated_ja_bn_all.jsonl"
QUALITIES = ("very_good", "medium", "rejected", "unverified")
MODEL = "openrouter/perplexity/pplx-decider-v1.3:free"


def load_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]


def main() -> None:
    verified = load_jsonl(VERIFIED)
    incoming = load_jsonl(INCOMING)
    verdicts = {}
    if VERDICTS.exists():
        for v in load_jsonl(VERDICTS):
            verdicts[v["id"]] = v

    by_quality: dict[str, list[dict]] = {q: [] for q in QUALITIES}
    for r in incoming:
        v = verdicts.get(r["id"])
        if v:
            r["quality"] = v["quality"]
            r["quality_reason"] = v.get("reason")
            r["quality_issues"] = v.get("issues", [])
            r["quality_confidence"] = v.get("confidence")
            r["quality_probs"] = v.get("probs")
            r["quality_method"] = v.get("method")
            r["quality_models"] = [MODEL]
            r["verified"] = v["quality"] != "rejected"
        else:
            r["quality"] = "unverified"
            r["verified"] = False
        by_quality[r["quality"]].append(r)

    OUT_ALL.parent.mkdir(parents=True, exist_ok=True)
    with OUT_ALL.open("w", encoding="utf-8") as f:
        for r in verified:
            r.setdefault("quality", "very_good")
            r["verified"] = True
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        for r in incoming:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    for q in QUALITIES:
        p = INC_DIR / "by_quality" / q / "arena_claude_bn_ja.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", encoding="utf-8") as f:
            for r in by_quality[q]:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    summary = {
        "verified_curated_rows": len(verified),
        "incoming_rows": len(incoming),
        "incoming_with_verdict": len(verdicts),
        "incoming_counts": {q: len(by_quality[q]) for q in QUALITIES},
        "combined_rows": len(verified) + len(incoming),
        "combined": str(OUT_ALL),
        "by_quality_dir": str(INC_DIR / "by_quality"),
        "license": "CC0-1.0 (incoming); per-row for pre-existing curated rows",
        "license_tier": "open",
        "verification_model": MODEL,
        "note": "Verified-only file curated_ja_bn.jsonl is unchanged; incoming rows are unverified until their verdict exists.",
    }
    (INC_DIR / "merge_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
