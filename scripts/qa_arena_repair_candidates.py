#!/usr/bin/env python3
"""Structural QA for research-only Arena NLLB repair candidates."""
from __future__ import annotations
import collections, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anukom.data.normalize import bengali_ratio

base = ROOT / "data/unified/curated/ja-bn/incoming/arena_claude/reviewed"
source = [json.loads(x) for x in (base / "arena_rejected_archive.jsonl").open(encoding="utf-8") if x.strip()]
candidates = [json.loads(x) for x in (base / "arena_repair_candidates_nllb_research_only.jsonl").open(encoding="utf-8") if x.strip()]
source_ids = [str(r["id"]) for r in source]
candidate_ids = [str(r["id"]) for r in candidates]
if len(set(source_ids)) != len(source_ids): raise SystemExit("duplicate source ID")
if len(set(candidate_ids)) != len(candidate_ids): raise SystemExit("duplicate candidate ID")
if set(source_ids) != set(candidate_ids): raise SystemExit(f"coverage mismatch: missing={len(set(source_ids)-set(candidate_ids))} extra={len(set(candidate_ids)-set(source_ids))}")
src_by_id = {str(r["id"]): r for r in source}
flags = collections.Counter()
bad = []
for r in candidates:
    s = src_by_id[str(r["id"])]["source"]
    t = r.get("proposed_target", "")
    reasons = []
    if not t.strip(): reasons.append("empty")
    if bengali_ratio(t) < 0.6: reasons.append("low_bengali_ratio")
    ratio = len(t.strip()) / max(len(s.strip()), 1)
    if ratio < 0.25 or ratio > 3.0: reasons.append("extreme_length_ratio")
    if t.strip() == s.strip(): reasons.append("copied_source")
    if any(x in t for x in ("\u09af\u09bc", "\u09a1\u09bc", "\u09a2\u09bc")): reasons.append("decomposed_nukta")
    for reason in reasons: flags[reason] += 1
    if reasons: bad.append({"id": r["id"], "batch": r.get("batch"), "reasons": reasons, "source": s, "proposal": t})
report = {"source_rows": len(source), "candidate_rows": len(candidates), "unique_ids": len(set(candidate_ids)), "missing_or_extra_ids": 0, "flag_counts": dict(flags), "flagged_rows": len(bad), "license": "CC-BY-NC-4.0; research-only; not release-ready"}
(base / "arena_repair_candidate_qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
with (base / "arena_repair_candidate_qa_flags.jsonl").open("w", encoding="utf-8") as f:
    for r in bad: f.write(json.dumps(r, ensure_ascii=False)+"\n")
print(json.dumps(report, ensure_ascii=False, indent=2))
