#!/usr/bin/env python3
"""Resumable merger for CJK→Bengali chunk verdicts.

Can be run after any wave of chunks. Validates every available verdict file against
its chunk, joins verdicts to canonical rows, writes per-language category files for
verified rows and updates progress summaries. Rows whose chunks have not been
verified yet are reported as pending and are not emitted to category files.
"""
from __future__ import annotations

import collections
import json
from pathlib import Path

BASE = Path("data/unified/verification_large/cjk")
VERDICTS = BASE / "verdicts"
FILES = {
    "ja": Path("data/unified/by_language/ja-bn/ja_bn.jsonl"),
    "ko": Path("data/unified/by_language/ko-bn/ko_bn.jsonl"),
    "zh": Path("data/unified/by_language/zh-bn/zh_bn.jsonl"),
}
OUT = Path("data/unified/verified/cjk")
REPORTS = Path("data/unified/reports")
QUALITIES = ("very_good", "medium", "rejected")
HARD_SCRIPT_FLAGS = {
    "foreign_arabic", "foreign_cyrillic", "foreign_devanagari", "foreign_thai",
    "foreign_greek", "foreign_hebrew", "bengali_in_source", "hangul_in_source",
    "cjk_in_ko_source", "kana_in_zh_source", "cjk_in_target", "hangul_in_target",
    "low_ko_hangul", "low_zh_han", "low_bengali_script",
}


def load_jsonl(p: Path):
    return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]


def main() -> None:
    manifest = json.loads((BASE / "chunk_manifest.json").read_text(encoding="utf-8"))
    chunk_info = {c["chunk"]: c for c in manifest["chunks"]}
    verdicts: dict[str, dict] = {}
    completed_chunks = []
    errors = []
    for p in sorted(VERDICTS.glob("cjk_*.jsonl")):
        if p.name not in chunk_info:
            errors.append(f"unknown verdict file {p.name}")
            continue
        info = chunk_info[p.name]
        rows = load_jsonl(p)
        if len(rows) != info["count"]:
            errors.append(f"{p.name}: {len(rows)} rows != expected {info['count']}")
            continue
        ids = [r.get("id") for r in rows]
        if len(set(ids)) != len(ids):
            errors.append(f"{p.name}: duplicate ids")
            continue
        chunk_path = BASE / "chunks" / p.name
        expected_ids = [json.loads(l)["id"] for l in chunk_path.open(encoding="utf-8") if l.strip()]
        if ids != expected_ids:
            errors.append(f"{p.name}: ids/order do not match input chunk")
            continue
        for r in rows:
            if r["id"] in verdicts:
                errors.append(f"duplicate id across chunks: {r['id']}")
            verdicts[r["id"]] = r
        completed_chunks.append(p.name)

    flags = {}
    auto_p = BASE / "auto_flags.jsonl"
    if auto_p.exists():
        for fl in load_jsonl(auto_p):
            flags[fl["id"]] = set(fl["flags"])

    by_lang: dict[str, list[dict]] = {l: [] for l in FILES}
    pending = collections.Counter()
    for lang, path in FILES.items():
        for r in load_jsonl(path):
            v = verdicts.get(r["id"])
            if v is None:
                pending[lang] += 1
                continue
            quality = v.get("quality")
            if quality not in QUALITIES:
                errors.append(f"bad quality for {r['id']}: {quality}")
                continue
            reason = v.get("reason", "")
            issues = v.get("issues", []) or []
            # Auto-QA flags are diagnostic only for this noisy OPUS/WikiMatrix pool:
            # foreign scripts can be legitimate quoted names, Greek symbols, etc.
            out = dict(r)
            out["quality"] = quality
            out["quality_reason"] = reason
            out["quality_issues"] = issues
            out["quality_auto_flags"] = sorted(flags.get(r["id"], set()))
            by_lang[lang].append(out)

    # remove previous verified outputs that are rewritten below
    if OUT.exists():
        import shutil
        shutil.rmtree(OUT)
    counts_by_lang = {}
    for lang, rows in by_lang.items():
        d = OUT / f"{lang}-bn"
        d.mkdir(parents=True, exist_ok=True)
        with (d / f"{lang}_bn_verified.jsonl").open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        c = collections.Counter(r["quality"] for r in rows)
        counts_by_lang[lang] = dict(c)
        for q in QUALITIES:
            qd = d / "by_quality" / q
            qd.mkdir(parents=True, exist_ok=True)
            with (qd / f"{lang}_bn.jsonl").open("w", encoding="utf-8") as f:
                for r in rows:
                    if r["quality"] == q:
                        f.write(json.dumps(r, ensure_ascii=False) + "\n")
    # combined across all CJK languages
    all_rows = [r for lang in ("ja", "ko", "zh") for r in by_lang[lang]]
    if all_rows:
        with (OUT / "cjk_all_verified.jsonl").open("w", encoding="utf-8") as f:
            for r in all_rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        for q in QUALITIES:
            qd = OUT / "by_quality" / q
            qd.mkdir(parents=True, exist_ok=True)
            with (qd / "cjk_all.jsonl").open("w", encoding="utf-8") as f:
                for r in all_rows:
                    if r["quality"] == q:
                        f.write(json.dumps(r, ensure_ascii=False) + "\n")

    total = manifest["total"]
    done = len(verdicts)
    overall = collections.Counter()
    for rows in by_lang.values():
        overall.update(r["quality"] for r in rows)
    progress = {
        "total": total,
        "completed_rows": done,
        "pending_rows": total - done,
        "completed_chunks": len(completed_chunks),
        "total_chunks": len(manifest["chunks"]),
        "chunks": completed_chunks,
        "counts": dict(overall),
        "by_language": {
            l: {
                "rows_verified": len(by_lang[l]),
                "pending": pending[l],
                "counts": counts_by_lang.get(l, {}),
            }
            for l in FILES
        },
        "errors": errors,
        "complete": done == total,
    }
    (REPORTS / "cjk_verification_progress.json").write_text(
        json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "completed_rows": done, "pending_rows": total - done,
        "completed_chunks": len(completed_chunks), "total_chunks": len(manifest["chunks"]),
        "counts": dict(overall), "errors": errors,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
