#!/usr/bin/env python3
"""Audit data/good quality/unverified/bn_ja_all_unique_merged.json row by row.

Checks (all 101k rows):
  structural  - missing/empty bn or ja, duplicate ids, duplicate pairs, bn == ja
  deterministic QA - script ratios, foreign scripts, length ratio, number mismatch,
                     quote balance, newline / stray whitespace
  semantic    - reuses existing decision-model verdicts (matched by the exact
                (ja, bn) pair) from the Arena verification run

Writes:
  data/good quality/unverified/bn_ja_all_unique_merged_issues.jsonl  {id, issues, severity}
  data/good quality/unverified/bn_ja_all_unique_merged_audit_summary.json
  /tmp/bn_ja_merged_pending.jsonl   rows still needing a semantic verdict
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ingest_bn_ja_incoming import check_pair  # noqa: E402

SRC = Path("data/good quality/unverified/bn_ja_all_unique_merged.json")
OUT = Path("data/good quality/unverified/bn_ja_all_unique_merged_issues.jsonl")
SUMMARY = Path("data/good quality/unverified/bn_ja_all_unique_merged_audit_summary.json")
PENDING = Path("/tmp/bn_ja_merged_pending.jsonl")
VERDICTS = Path("data/unified/curated/ja-bn/incoming/arena_claude/verdicts/verdicts.jsonl")
INCOMING = Path("data/unified/curated/ja-bn/incoming/arena_claude/arena_claude_bn_ja.jsonl")
VERDICTS2 = Path("data/good quality/unverified/verdicts_merged/verdicts.jsonl")
PENDING2 = Path("/tmp/bn_ja_merged_pending.jsonl")


def main() -> None:
    rows = json.loads(SRC.read_text(encoding="utf-8"))
    print(f"rows: {len(rows):,}", flush=True)

    pair_to_verdict: dict[tuple[str, str], dict] = {}
    if VERDICTS.exists() and INCOMING.exists():
        inc = {json.loads(l)["id"]: json.loads(l) for l in INCOMING.open(encoding="utf-8") if l.strip()}
        for line in VERDICTS.open(encoding="utf-8"):
            if not line.strip():
                continue
            v = json.loads(line)
            r = inc.get(v["id"])
            if r:
                pair_to_verdict[(r["source"].strip(), r["target"].strip())] = v
    if VERDICTS2.exists() and PENDING2.exists():
        pend = {json.loads(l)["id"]: json.loads(l) for l in PENDING2.open(encoding="utf-8") if l.strip()}
        for line in VERDICTS2.open(encoding="utf-8"):
            if not line.strip():
                continue
            v = json.loads(line)
            r = pend.get(v["id"])
            if r:
                pair_to_verdict[(r["source"].strip(), r["target"].strip())] = v
    print(f"reusable verdicts: {len(pair_to_verdict):,}", flush=True)

    id_counts = collections.Counter(r.get("id") for r in rows)
    pair_counts = collections.Counter((str(r.get("ja", "")).strip(), str(r.get("bn", "")).strip()) for r in rows)
    issue_counts: collections.Counter[str] = collections.Counter()
    severity_counts: collections.Counter[str] = collections.Counter()
    out_rows = []
    pending = []
    no_verdict = 0
    for r in rows:
        rid = r.get("id")
        ja = str(r.get("ja", "")).strip()
        bn = str(r.get("bn", "")).strip()
        issues: list[str] = []
        if not bn or not ja:
            issues.append("empty_side")
        if id_counts[rid] > 1:
            issues.append("duplicate_id")
        if pair_counts[(ja, bn)] > 1:
            issues.append("duplicate_pair")
        if bn and bn == ja:
            issues.append("bn_equals_ja")
        for f in check_pair(bn, ja):
            issues.append(f)
        v = pair_to_verdict.get((ja, bn))
        if v:
            if v["quality"] == "rejected":
                tags = ",".join(v.get("issues") or []) or "unspecified"
                issues.append(f"semantic_rejected({tags})")
            elif v["quality"] == "medium":
                tags = ",".join(v.get("issues") or []) or "unspecified"
                issues.append(f"semantic_medium({tags})")
        else:
            no_verdict += 1
            pending.append({"id": rid, "source": ja, "target": bn})

        severity = "ok"
        if any(i.startswith(("empty_side", "semantic_rejected", "duplicate_pair", "bn_equals_ja",
                             "low_bn_script", "low_ja_script")) or "foreign_" in i for i in issues):
            severity = "bad"
        elif issues:
            severity = "warn"
        if issues:
            out_rows.append({"id": rid, "severity": severity, "issues": issues})
            for i in issues:
                key = i.split("(")[0]
                issue_counts[key] += 1
            severity_counts[severity] += 1

    with OUT.open("w", encoding="utf-8") as f:
        for r in out_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with PENDING.open("w", encoding="utf-8") as f:
        for r in pending:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    summary = {
        "total_rows": len(rows),
        "rows_with_issues": len(out_rows),
        "severity": dict(severity_counts),
        "issue_counts": dict(issue_counts.most_common()),
        "rows_without_semantic_verdict": no_verdict,
        "pending_file": str(PENDING),
        "issues_file": str(OUT),
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
