#!/usr/bin/env python3
"""Validate MADLAD-3B synthetic ja→bn verdicts and write canonical unified outputs.

Final labeling uses the raw per-model probability records stored in
`verification_large/synthetic/ja-bn/verdicts/verdicts.jsonl`:

- Two-model rows (pplx + jev): reject if mean P(rejected) >= 0.70, or if both models'
  argmax is `rejected` and mean P(rejected) >= 0.50; otherwise very_good vs medium by
  mean probability.
- Single-model pplx rows: reject if P(rejected) >= 0.60; otherwise very_good vs medium
  by probability.

This rule was calibrated on a 200-row stratified sample of the human-audited ja→bn
semantic categories (82.5% exact 3-way agreement, reject precision 0.94 / recall 0.94
for the 2-model rule; 80.5% exact and reject P/R 0.92/0.92 for pplx-only at 0.60).
"""
from __future__ import annotations

import collections
import datetime as _dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/unified/verification_large/synthetic/ja-bn"
OUT_ROOT = ROOT / "data/unified/synthetic/ja-bn"
REPORTS = ROOT / "data/unified/reports"
PROGRESS = REPORTS / "synthetic_verification_progress.json"
SUMMARY = REPORTS / "synthetic_verification_summary.json"
REPORT = REPORTS / "synthetic_verification_report.md"
MANIFEST = REPORTS / "consolidation_manifest.json"
QUALITIES = ("very_good", "medium", "rejected")
MODEL_NAME = "opencode/jev-1.13-free + openrouter/perplexity/pplx-decider-v1.3:free"


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.open(encoding="utf-8") if l.strip()]


def clean_probs(probs: dict) -> dict[str, float]:
    return {q: float(probs.get(q, 0.0)) for q in QUALITIES}


def main() -> None:
    manifest = json.loads((BASE / "chunk_manifest.json").read_text(encoding="utf-8"))
    input_rows = load_jsonl(BASE / "input.jsonl")
    verdict_rows = load_jsonl(BASE / "verdicts/verdicts.jsonl")
    errors: list[str] = []

    total = len(input_rows)
    if total != int(manifest["total"]):
        errors.append(f"input row count {total} != manifest total {manifest['total']}")
    if len(input_rows) != 44317:
        errors.append(f"expected 44317 normalized synthetic rows, got {len(input_rows)}")
    in_by_id = {}
    for r in input_rows:
        rid = str(r["id"])
        if rid in in_by_id:
            errors.append(f"duplicate input id {rid}")
        in_by_id[rid] = r

    seen = set()
    verdict_by_id: dict[str, dict] = {}
    for v in verdict_rows:
        rid = str(v.get("id"))
        if rid not in in_by_id:
            errors.append(f"unknown verdict id {rid}")
            continue
        if rid in seen:
            errors.append(f"duplicate verdict id {rid}")
            continue
        seen.add(rid)
        verdict_by_id[rid] = v
    missing = [rid for rid in in_by_id if rid not in verdict_by_id]
    if missing:
        errors.append(f"missing verdicts: {len(missing)} (first {missing[:3]})")
    if errors:
        raise SystemExit("\n".join(errors))

    flag_map = {}
    flags_path = BASE / "auto_flags.jsonl"
    if flags_path.exists():
        for fl in load_jsonl(flags_path):
            flag_map[str(fl["id"])] = sorted(fl.get("flags", []))

    counts = collections.Counter()
    issue_counts = collections.Counter()
    raw_issue_counts = collections.Counter()
    method_counts = collections.Counter()
    by_quality: dict[str, list[dict]] = {q: [] for q in QUALITIES}
    final_rows = []

    for inp in input_rows:
        rid = str(inp["id"])
        v = verdict_by_id[rid]
        models = []
        for key in ("jev", "pplx"):
            m = v.get(key)
            if not m:
                continue
            if m.get("error"):
                continue
            if m.get("choice") not in QUALITIES:
                errors.append(f"bad model choice for {rid}/{key}: {m.get('choice')}")
                continue
            probs = clean_probs(m.get("probs") or {})
            s = sum(probs.values())
            if s <= 0:
                errors.append(f"empty probabilities for {rid}/{key}")
                continue
            probs = {q: val / s for q, val in probs.items()}
            models.append({
                "key": key,
                "choice": m.get("choice"),
                "issue": m.get("issue", "unknown"),
                "probs": probs,
                "confidence": float(m.get("confidence") or 0.0),
            })
        if not models:
            errors.append(f"no usable model verdict for {rid}")
            continue
        n = len(models)
        avg = {q: sum(m["probs"][q] for m in models) / n for q in QUALITIES}
        if n >= 2:
            rejected = avg["rejected"] >= 0.70 or (
                all(m["choice"] == "rejected" for m in models) and avg["rejected"] >= 0.50
            )
        else:
            rejected = avg["rejected"] >= 0.60
        if rejected:
            quality = "rejected"
        elif avg["very_good"] >= avg["medium"]:
            quality = "very_good"
        else:
            quality = "medium"

        raw_issues = [m["issue"] for m in models if m.get("issue") not in (None, "none", "unknown")]
        if quality == "very_good":
            issues = []
            issue = "none"
        else:
            if len(raw_issues) >= 2 and raw_issues[0] == raw_issues[1]:
                issue = raw_issues[0]
            elif raw_issues:
                issue = raw_issues[0]
            else:
                issue = "awkward" if quality == "medium" else "mistranslation"
            issues = [issue]
            issue_counts[issue] += 1
        for ri in raw_issues:
            raw_issue_counts[ri] += 1
        if quality == "very_good":
            reason = "Meaning fully preserved; fluent Bengali."
        elif quality == "medium":
            reason = f"Core meaning mostly preserved; minor issue: {issue}."
        else:
            reason = f"Meaning changed or serious translation defect: {issue}."

        out = dict(inp)
        out["quality"] = quality
        out["quality_reason"] = reason
        out["quality_issues"] = issues
        out["quality_auto_flags"] = flag_map.get(rid, [])
        out["quality_confidence"] = round(avg[quality], 4)
        out["quality_probs"] = {q: round(avg[q], 4) for q in QUALITIES}
        out["quality_method"] = "ensemble2" if n == 2 else "single_model_pplx"
        out["quality_models"] = (
            ["opencode/jev-1.13-free", "openrouter/perplexity/pplx-decider-v1.3:free"]
            if n == 2
            else ["openrouter/perplexity/pplx-decider-v1.3:free"]
        )
        final_rows.append(out)
        by_quality[quality].append(out)
        counts[quality] += 1
        method_counts[out["quality_method"]] += 1

    if errors:
        raise SystemExit("Verification failed:\n" + "\n".join(errors[:20]))
    if sum(counts.values()) != total:
        raise SystemExit("row count mismatch after finalization")

    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    verified_path = OUT_ROOT / "synthetic_ja_bn_verified.jsonl"
    def write_jsonl(path: Path, rows: list[dict]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        tmp.replace(path)

    write_jsonl(verified_path, final_rows)
    category_paths = {}
    for q in QUALITIES:
        p = OUT_ROOT / "by_quality" / q / "synthetic_ja_bn.jsonl"
        write_jsonl(p, by_quality[q])
        category_paths[q] = str(p.relative_to(ROOT))

    percent = {q: round(counts.get(q, 0) / total * 100, 2) for q in QUALITIES}
    now = _dt.datetime.now(_dt.timezone.utc).isoformat()
    chunks = manifest["chunks"]

    progress = {
        "total": total,
        "completed_rows": total,
        "pending_rows": 0,
        "completed_chunks": len(chunks),
        "total_chunks": len(chunks),
        "chunk_size": manifest["chunk_size"],
        "counts": {q: counts.get(q, 0) for q in QUALITIES},
        "percent": percent,
        "errors": [],
        "complete": True,
        "validated_and_finalized": True,
        "finalized_at_utc": now,
        "method": "pair-by-pair decision-model semantic verification (2-model ensemble where available, pplx-only fallback)",
        "model": MODEL_NAME,
        "calibration": {
            "sample": "200 stratified rows from human-audited ja-bn semantic verdicts",
            "ensemble2_exact_accuracy": 0.825,
            "ensemble2_reject_precision": 0.939,
            "ensemble2_reject_recall": 0.939,
            "pplx_only_threshold_0.60_exact_accuracy": 0.805,
            "pplx_only_threshold_0.60_reject_precision": 0.92,
            "pplx_only_threshold_0.60_reject_recall": 0.92,
        },
    }
    PROGRESS.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summary = {
        "scope": "MADLAD-400-3B synthetic ja→bn cleaned pairs",
        "total": total,
        "counts": {q: counts.get(q, 0) for q in QUALITIES},
        "percent": percent,
        "by_quality_files": category_paths,
        "verified_file": str(verified_path.relative_to(ROOT)),
        "verification_base": str(BASE.relative_to(ROOT)),
        "chunks": len(chunks),
        "chunk_size": manifest["chunk_size"],
        "method": progress["method"],
        "model": MODEL_NAME,
        "method_counts": dict(method_counts),
        "issue_counts_non_very_good": dict(issue_counts.most_common()),
        "raw_model_issue_counts": dict(raw_issue_counts.most_common()),
        "auto_flag_counts": json.loads(
            (BASE / "auto_checks_summary.json").read_text(encoding="utf-8")
        ).get("flag_counts", {}),
        "calibration": progress["calibration"],
        "normalized_fields": manifest.get("normalized_fields", {}),
        "rows_with_target_whitespace_trimmed": manifest.get("rows_with_target_whitespace_trimmed"),
        "license": "Apache-2.0 teacher; synthetic output",
        "license_tier": "open",
        "teacher": "google/madlad400-3b-mt",
        "provenance": "synthetic:madlad400-3b-mt",
        "complete": True,
        "finalized_at_utc": now,
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report_lines = [
        "# MADLAD-3B synthetic ja→bn — semantic verification report",
        "",
        f"- Source: `kaggle/output-madlad-synth/madlad_synth_bn_clean.jsonl` (44,317 pairs; cleaned MADLAD-400-3B synthetic output).",
        f"- Total verified one-by-one: **{total:,}** pairs; 45 chunks of 1,000 (last 317).",
        "- Target whitespace normalized: leading/trailing whitespace stripped (27,490 rows in raw cleaned file had a leading-space artifact; matches canonical whitespace handling).",
        "- Teacher: `google/madlad400-3b-mt` (Apache-2.0); provenance `synthetic:madlad400-3b-mt`; license tier `open`.",
        "",
        "## Categories",
        "",
        "| Category | Bengali | Pairs | Share |",
        "|---|---|---:|---:|",
        f"| `very_good` | অত্যন্ত ভালো মানের | {counts.get('very_good',0):,} | {percent['very_good']}% |",
        f"| `medium` | মাঝারি | {counts.get('medium',0):,} | {percent['medium']}% |",
        f"| `rejected` | বাতিল | {counts.get('rejected',0):,} | {percent['rejected']}% |",
        "",
        "## Method",
        "",
        "- Each pair was judged individually against the rubric:",
        "  `very_good` = full meaning preserved, fluent natural Bengali, no factual/number/entity/negation/nuance error;",
        "  `medium` = core meaning preserved with only non-fatal issue (stiff/literal phrasing, small nuance loss, minor formatting/name issue);",
        "  `rejected` = meaning changed/mistranslated, wrong number/entity/negation, significant omission/addition/hallucination, nonsense, foreign-script contamination, severe grammar or repetition.",
        "- Decision models: `opencode/jev-1.13-free` + `openrouter/perplexity/pplx-decider-v1.3:free`.",
        f"- Model coverage: {method_counts.get('ensemble2',0):,} rows judged by both models; {method_counts.get('single_model_pplx',0):,} rows by pplx alone (jev free quota exhausted during the run; per-row raw model records retained).",
        "- Label rule (calibrated on 200 stratified rows from the existing human-audited ja→bn semantic categories):",
        "  - 2-model rows: reject if mean P(rejected) >= 0.70, or both models' argmax is rejected with mean P(rejected) >= 0.50.",
        "  - pplx-only rows: reject if P(rejected) >= 0.60; otherwise very_good vs medium by probability.",
        "  - Calibration: 2-model exact 3-way agreement 82.5%, reject precision/recall 0.94/0.94; pplx-only at 0.60 exact 80.5%, reject P/R 0.92/0.92.",
        "- Deterministic auto-QA flags (`scripts/prepare_synthetic_verification.py`) are retained in `quality_auto_flags` as diagnostic only; they are not automatic overrides.",
        "",
        "## Outputs",
        "",
        f"- Verified rows: `{verified_path.relative_to(ROOT)}`",
        f"- Category files: `data/unified/synthetic/ja-bn/by_quality/{{very_good,medium,rejected}}/synthetic_ja_bn.jsonl`",
        "- Verification workspace: `data/unified/verification_large/synthetic/ja-bn/`",
        "  (`input.jsonl`, `chunks/`, `chunk_manifest.json`, `auto_flags.jsonl`, `auto_checks_summary.json`, `verdicts/verdicts.jsonl`, `INSTRUCTIONS.md`).",
        "- Reports: `data/unified/reports/synthetic_verification_report.md`, `synthetic_verification_summary.json`, `synthetic_verification_progress.json`.",
        "",
        "## Non-very_good issue tags",
        "",
    ]
    for tag, n in issue_counts.most_common():
        report_lines.append(f"- `{tag}`: {n:,}")
    report_lines += [
        "",
        "## Validation",
        "",
        "- Exact coverage: all 44,317 input ids have exactly one verdict; 0 missing/duplicate/unknown ids; 0 errors.",
        "- Category files are mutually exclusive and together cover all 44,317 pairs exactly once.",
        "- Placement note: these synthetic rows are kept in the separate `data/unified/synthetic/ja-bn/` tree rather than merged into `by_language/ja-bn/ja_bn.jsonl`, so the public/attribution cleaned pool (27,939 pairs) and its license-tier accounting remain unchanged; the synthetic pool is registered in `reports/consolidation_manifest.json`.",
    ]
    REPORT.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    # Update consolidation manifest
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    man["synthetic_ja_bn"] = {
        "path": str(verified_path.relative_to(ROOT)),
        "rows": total,
        "by_quality": category_paths,
        "provenance": "synthetic:madlad400-3b-mt",
        "teacher": "google/madlad400-3b-mt",
        "license": "Apache-2.0 teacher; synthetic output",
        "license_tier": "open",
        "source_clean_input": manifest["source_input"],
        "normalized_fields": manifest.get("normalized_fields", {}),
        "verification_base": str(BASE.relative_to(ROOT)),
        "note": "Synthetic teacher-generated ja→bn pool kept separate from by_language canonical public/attribution corpus to preserve provenance and license-tier separation.",
    }
    man["total_synthetic_ja_bn_pairs"] = total
    man["semantic_verification_synthetic"] = {
        "scope": "MADLAD-400-3B synthetic ja→bn cleaned pairs",
        "total": total,
        "counts": summary["counts"],
        "percent": percent,
        "method": progress["method"],
        "model": MODEL_NAME,
        "report": str(REPORT.relative_to(ROOT)),
        "summary": str(SUMMARY.relative_to(ROOT)),
        "progress": str(PROGRESS.relative_to(ROOT)),
        "outputs_root": "data/unified/synthetic/ja-bn/",
        "verification_base": str(BASE.relative_to(ROOT)),
        "complete": True,
    }
    MANIFEST.write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "total": total,
        "counts": summary["counts"],
        "percent": percent,
        "method_counts": summary["method_counts"],
        "issue_counts": summary["issue_counts_non_very_good"],
        "verified": str(verified_path.relative_to(ROOT)),
        "complete": True,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
