#!/usr/bin/env python3
"""Validate the consolidated data/unified tree and semantic category outputs."""
from __future__ import annotations

import collections
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UNI = ROOT / "data/unified"
CUR = UNI / "curated/ja-bn/curated_ja_bn.jsonl"
QUALITIES = ("very_good", "medium", "rejected")


def main() -> None:
    m = json.loads((UNI / "reports/consolidation_manifest.json").read_text(encoding="utf-8"))
    errors = []
    for lang, rel in m["canonical_by_language"]["files"].items():
        p = ROOT / rel
        if not p.exists():
            errors.append(f"missing canonical file {rel}")
            continue
        if p.stat().st_size == 0:
            errors.append(f"empty canonical file {rel}")
    rows = [json.loads(l) for l in CUR.open(encoding="utf-8") if l.strip()]
    if len(rows) != m["total_curated_ja_bn_pairs"]:
        errors.append(f"curated row count {len(rows)} != manifest {m['total_curated_ja_bn_pairs']}")
    if [r["id"] for r in rows] != list(range(1, len(rows) + 1)):
        errors.append("curated canonical ids not sequential 1..N")
    c = collections.Counter(r.get("quality") for r in rows)
    for q in QUALITIES:
        if not c.get(q):
            errors.append(f"no rows in category {q}")
    # category files must match canonical quality labels exactly
    for q in QUALITIES:
        p = UNI / f"curated/ja-bn/by_quality/{q}/curated_ja_bn.jsonl"
        if not p.exists():
            errors.append(f"missing category file {p}")
            continue
        qrows = [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]
        if any(r.get("quality") != q for r in qrows):
            errors.append(f"wrong quality label in {p}")
        if len(qrows) != c.get(q, 0):
            errors.append(f"category count mismatch {q}: {len(qrows)} vs {c.get(q, 0)}")
    cjk_progress = UNI / "reports/cjk_verification_progress.json"
    cjk = {"complete": None}
    if cjk_progress.exists():
        cp = json.loads(cjk_progress.read_text(encoding="utf-8"))
        cjk = {"complete": cp.get("complete"), "completed_rows": cp.get("completed_rows"), "counts": cp.get("counts")}
        if not cp.get("complete"):
            errors.append("CJK verification not complete")
        for lang in ("ja", "ko", "zh"):
            p = UNI / f"verified/cjk/{lang}-bn/{lang}_bn_verified.jsonl"
            if not p.exists():
                errors.append(f"missing verified CJK file {p}")
            qdir = UNI / f"verified/cjk/{lang}-bn/by_quality"
            for q in QUALITIES:
                if not (qdir / q / f"{lang}_bn.jsonl").exists():
                    errors.append(f"missing CJK category file {q}/{lang}")
    def fast_count_lines(path: Path) -> int:
        n = 0
        with path.open("rb") as f:
            while True:
                chunk = f.read(16 * 1024 * 1024)
                if not chunk:
                    break
                n += chunk.count(b"\n")
        return n

    en_bn_progress = UNI / "reports/en_bn_verification_progress.json"
    en_bn = {"complete": None}
    if en_bn_progress.exists():
        ep = json.loads(en_bn_progress.read_text(encoding="utf-8"))
        en_bn = {
            "complete": bool(
                ep.get("complete")
                and ep.get("validated_and_finalized")
                and not ep.get("errors")
            ),
            "completed_rows": ep.get("completed_rows"),
            "counts": ep.get("counts"),
        }
        if not en_bn["complete"]:
            errors.append("en-bn verification not complete/finalized")
        else:
            total = int(ep["total"])
            if total != int(m["canonical_by_language"]["counts"]["en-bn"]):
                errors.append(
                    f"en-bn progress total {total} != manifest "
                    f"{m['canonical_by_language']['counts']['en-bn']}"
                )
            ec = {q: int(ep["counts"].get(q, 0)) for q in QUALITIES}
            if sum(ec.values()) != total:
                errors.append(f"en-bn quality counts sum {sum(ec.values())} != {total}")
            verified = UNI / "verified/en-bn/en_bn_verified.jsonl"
            if not verified.exists() or verified.stat().st_size == 0:
                errors.append(f"missing/empty verified en-bn file {verified}")
            elif fast_count_lines(verified) != total:
                errors.append(
                    f"en-bn verified line count mismatch for {verified}: "
                    f"{fast_count_lines(verified)} != {total}"
                )
            for q in QUALITIES:
                p = UNI / f"verified/en-bn/by_quality/{q}/en_bn.jsonl"
                if not p.exists() or p.stat().st_size == 0:
                    errors.append(f"missing/empty en-bn category file {p}")
                elif fast_count_lines(p) != ec[q]:
                    errors.append(
                        f"en-bn category line count mismatch {q}: "
                        f"{fast_count_lines(p)} != {ec[q]}"
                    )
            for rel in (
                "data/unified/reports/en_bn_verification_summary.json",
                "data/unified/reports/en_bn_verification_report.md",
            ):
                if not (ROOT / rel).exists():
                    errors.append(f"missing en-bn report/summary {rel}")
            if not m.get("semantic_verification_en_bn", {}).get("complete"):
                errors.append("manifest missing complete semantic_verification_en_bn")

    synth_progress = UNI / "reports/synthetic_verification_progress.json"
    synth = {"complete": None}
    if synth_progress.exists():
        sp = json.loads(synth_progress.read_text(encoding="utf-8"))
        synth = {
            "complete": bool(sp.get("complete") and sp.get("validated_and_finalized") and not sp.get("errors")),
            "completed_rows": sp.get("completed_rows"),
            "counts": sp.get("counts"),
        }
        if not synth["complete"]:
            errors.append("synthetic ja-bn verification not complete/finalized")
        else:
            total = int(sp["total"])
            if total != int(m.get("total_synthetic_ja_bn_pairs", -1)):
                errors.append(
                    f"synthetic progress total {total} != manifest "
                    f"{m.get('total_synthetic_ja_bn_pairs')}"
                )
            sc = {q: int(sp["counts"].get(q, 0)) for q in QUALITIES}
            if sum(sc.values()) != total:
                errors.append(f"synthetic quality counts sum {sum(sc.values())} != {total}")
            verified = UNI / "synthetic/ja-bn/synthetic_ja_bn_verified.jsonl"
            if not verified.exists() or verified.stat().st_size == 0:
                errors.append(f"missing/empty verified synthetic file {verified}")
            elif fast_count_lines(verified) != total:
                errors.append(
                    f"synthetic verified line count mismatch for {verified}: "
                    f"{fast_count_lines(verified)} != {total}"
                )
            for q in QUALITIES:
                p = UNI / f"synthetic/ja-bn/by_quality/{q}/synthetic_ja_bn.jsonl"
                if not p.exists():
                    errors.append(f"missing synthetic category file {p}")
                elif fast_count_lines(p) != sc[q]:
                    errors.append(
                        f"synthetic category line count mismatch {q}: "
                        f"{fast_count_lines(p)} != {sc[q]}"
                    )
            for rel in (
                "data/unified/reports/synthetic_verification_summary.json",
                "data/unified/reports/synthetic_verification_report.md",
            ):
                if not (ROOT / rel).exists():
                    errors.append(f"missing synthetic report/summary {rel}")
            if not m.get("semantic_verification_synthetic", {}).get("complete"):
                errors.append("manifest missing complete semantic_verification_synthetic")

    report = {
        "ok": not errors,
        "errors": errors,
        "canonical_by_language": m["canonical_by_language"]["counts"],
        "curated_rows": len(rows),
        "quality_counts": dict(c),
        "cjk_verification": cjk,
        "synthetic_verification": synth,
        "en_bn_verification": en_bn,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
