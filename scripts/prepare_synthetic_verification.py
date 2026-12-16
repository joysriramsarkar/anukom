#!/usr/bin/env python3
"""Prepare MADLAD-3B synthetic ja→bn pairs for one-by-one semantic verification.

- Reads the cleaned synthetic output `kaggle/output-madlad-synth/madlad_synth_bn_clean.jsonl`.
- Normalizes the MADLAD target by stripping leading/trailing whitespace (27,437 rows had a
  leading space artifact; canonical corpora in `data/unified` are whitespace-trimmed).
- Writes a frozen verification input, chunk files (1000 pairs per chunk), chunk manifest,
  and deterministic auto-QA diagnostic flags under
  `data/unified/verification_large/synthetic/ja-bn/`.
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "kaggle/output-madlad-synth/madlad_synth_bn_clean.jsonl"
BASE = ROOT / "data/unified/verification_large/synthetic/ja-bn"
CHUNK_SIZE = 1000

BN = re.compile(r"[\u0980-\u09ff]")
KANA = re.compile(r"[\u3040-\u30ff]")
HAN = re.compile(r"[\u4e00-\u9fff]")
HANGUL = re.compile(r"[\uac00-\ud7af]")
FOREIGN = {
    "arabic": re.compile(r"[\u0600-\u06ff]"),
    "cyrillic": re.compile(r"[\u0400-\u04ff]"),
    "devanagari": re.compile(r"[\u0900-\u0963\u0966-\u097f]"),
    "thai": re.compile(r"[\u0e00-\u0e7f]"),
    "greek": re.compile(r"[\u0370-\u03ff]"),
    "hebrew": re.compile(r"[\u0590-\u05ff]"),
}
BN_DIG = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def ratio(s: str, pat: re.Pattern[str]) -> float:
    ns = "".join(s.split())
    return len(pat.findall(ns)) / max(len(ns), 1) if ns else 0.0


def qa_flags(src: str, tgt: str) -> list[str]:
    flags: list[str] = []
    if ratio(src, KANA) < 0.05:
        flags.append("low_ja_kana")
    if BN.search(src):
        flags.append("bengali_in_source")
    for name, pat in FOREIGN.items():
        if pat.search(src) or pat.search(tgt):
            flags.append(f"foreign_{name}")
    if HANGUL.search(src):
        flags.append("hangul_in_source")
    if HAN.search(tgt) or KANA.search(tgt):
        flags.append("cjk_in_target")
    if HANGUL.search(tgt):
        flags.append("hangul_in_target")
    if ratio(tgt, BN) < 0.50:
        flags.append("low_bengali_script")
    if re.search(r"[A-Za-z]{3,}", tgt):
        flags.append("latin_words_target")
    if re.search(r"[A-Za-z]{3,}", src):
        flags.append("latin_words_source")
    if "\n" in src or "\n" in tgt or "\r" in src or "\r" in tgt:
        flags.append("newline")
    if src != src.strip() or tgt != tgt.strip() or "  " in src or "  " in tgt:
        flags.append("extra_whitespace")
    bnums = sorted(int(t.translate(BN_DIG)) for t in re.findall(r"[0-9০-৯]+", tgt))
    snums = sorted(int(t) for t in re.findall(r"[0-9]+", src))
    if bnums != snums:
        flags.append("digit_number_mismatch")
    for a, b in [("「", "」"), ("『", "』"), ("“", "”"), ("(", ")"), ("（", "）")]:
        if src.count(a) != src.count(b) or tgt.count(a) != tgt.count(b):
            flags.append("unbalanced_quotes")
            break
    return flags


def main() -> None:
    base = BASE
    base.mkdir(parents=True, exist_ok=True)
    chunks_dir = base / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    verdicts_dir = base / "verdicts"
    verdicts_dir.mkdir(parents=True, exist_ok=True)

    raw_rows = []
    with DEFAULT_INPUT.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            raw_rows.append(json.loads(line))

    rows = []
    seen_ids = set()
    seen_pairs = set()
    dup_ids = 0
    dup_pairs = 0
    stripped = 0
    for r in raw_rows:
        rid = str(r["id"])
        if rid in seen_ids:
            dup_ids += 1
            raise SystemExit(f"duplicate id in synthetic input: {rid}")
        seen_ids.add(rid)
        src = str(r["source"])
        tgt_raw = str(r["target"])
        tgt = tgt_raw.strip()
        if tgt != tgt_raw:
            stripped += 1
        if not src.strip() or not tgt.strip():
            raise SystemExit(f"empty source/target for {rid}")
        if r.get("src_lang") != "ja" or r.get("tgt_lang") != "bn":
            raise SystemExit(f"unexpected language pair for {rid}")
        pair = (src, tgt)
        if pair in seen_pairs:
            dup_pairs += 1
        seen_pairs.add(pair)
        out = dict(r)
        out["target"] = tgt
        rows.append(out)

    with (base / "input.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Deterministic QA flags (diagnostic; not automatic overrides)
    flag_counts: collections.Counter[str] = collections.Counter()
    with (base / "auto_flags.jsonl").open("w", encoding="utf-8") as fh:
        for r in rows:
            flags = qa_flags(r["source"], r["target"])
            for fl in flags:
                flag_counts[fl] += 1
            if flags:
                fh.write(json.dumps({"id": r["id"], "src_lang": "ja", "flags": flags}, ensure_ascii=False) + "\n")
    auto_summary = {
        "rows": len(rows),
        "flag_counts": dict(flag_counts.most_common()),
        "note": "Deterministic diagnostic flags only; verdicts are semantic judgments.",
    }
    (base / "auto_checks_summary.json").write_text(
        json.dumps(auto_summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # Chunks + manifest
    chunks_meta = []
    for idx in range(0, len(rows), CHUNK_SIZE):
        part = rows[idx:idx + CHUNK_SIZE]
        name = f"synthetic_ja_{idx // CHUNK_SIZE:03d}.jsonl"
        with (chunks_dir / name).open("w", encoding="utf-8") as f:
            for r in part:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        chunks_meta.append({
            "chunk": name,
            "start_index": idx,
            "count": len(part),
            "first_id": part[0]["id"],
            "last_id": part[-1]["id"],
        })
    manifest = {
        "total": len(rows),
        "chunk_size": CHUNK_SIZE,
        "source_input": str(DEFAULT_INPUT.relative_to(ROOT)),
        "normalized_fields": {"target": "strip leading/trailing whitespace"},
        "rows_with_target_whitespace_trimmed": stripped,
        "duplicate_ids": dup_ids,
        "duplicate_pairs": dup_pairs,
        "chunks": chunks_meta,
    }
    (base / "chunk_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    instructions = """# Synthetic ja→bn semantic verification

Judged pair-by-pair (two independent decision models, ensemble):

- `opencode/jev-1.13-free` (provider `opencode`)
- `openrouter/perplexity/pplx-decider-v1.3:free` (provider `openrouter`)

Rubric:
- `very_good`: full meaning preserved (all facts/numbers/negation/entities/nuance), fluent natural Bengali, no omissions or additions.
- `medium`: core meaning mostly preserved, non-fatal issues only (literal/stiff phrasing, small nuance loss, minor awkwardness, minor name/acronym formatting).
- `rejected`: meaning changed or mistranslated, wrong number/entity/negation, significant omission/addition/hallucination, nonsense, foreign-script leak, severe grammar, repetition.

Final label: reject if mean `P(rejected) >= 0.70` (calibrated on a 200-row stratified sample of the
human-audited ja→bn semantics: reject precision 0.97 / recall 0.91, exact 3-way agreement 82.5%);
otherwise choose `very_good` vs `medium` by mean probability. Raw verdicts with both models'
choices and probabilities are stored in `verdicts/verdicts.jsonl`.
"""
    (base / "INSTRUCTIONS.md").write_text(instructions, encoding="utf-8")

    print(json.dumps({
        "rows": len(rows),
        "chunks": len(chunks_meta),
        "target_trimmed": stripped,
        "duplicate_ids": dup_ids,
        "duplicate_pairs": dup_pairs,
        "auto_flags": auto_summary["flag_counts"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
