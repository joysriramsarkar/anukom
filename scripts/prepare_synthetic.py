#!/usr/bin/env python3
"""Filter and decontaminate teacher-generated synthetic pairs before SFT/distillation.

Input : MADLAD-3B synthetic JSONL (fields source/target/src_lang/tgt_lang/...)
Steps :
  1. reuse scripts/clean_large_datasets.py::check_record (script, length ratio,
     garbled Bengali, repetition, entity/number preservation)
  2. 13-gram decontamination against FLORES-200 / IN22 / bn-ja dev+test
  3. exact normalized dedup (within synthetic + against existing clean train rows)
Output: data/processed/synthetic_clean.jsonl + synthetic_clean_summary.json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from clean_large_datasets import check_record  # noqa: E402
from anukom.data.decontaminate import Decontaminator  # noqa: E402


def load_eval_texts() -> tuple[Decontaminator, list[str]]:
    paths = sorted((ROOT / "data/eval").glob("flores200_*_dev*.jsonl"))
    paths += [
        ROOT / "data/eval/in22_gen.jsonl",
        ROOT / "data/eval/in22_conv.jsonl",
        ROOT / "data/eval/bn_ja_goodquality_dev.jsonl",
        ROOT / "data/eval/bn_ja_goodquality_test.jsonl",
    ]
    texts: list[str] = []
    for p in paths:
        if not p.exists():
            continue
        with p.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                texts.append(r["source"])
                texts.append(r["target"])
    return Decontaminator(texts, n=13), [str(p.relative_to(ROOT)) for p in paths if p.exists()]


def norm(s: str) -> str:
    return " ".join(s.split()).lower()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="kaggle/output-madlad-synth/madlad_synth_bn.jsonl")
    ap.add_argument("--output", default="data/processed/synthetic_clean.jsonl")
    ap.add_argument("--existing", default="data/processed/train_v1_balanced_clean.jsonl",
                    help="existing clean train JSONL to dedup against")
    args = ap.parse_args()

    src_path = Path(args.input)
    if not src_path.is_absolute():
        src_path = ROOT / src_path
    if not src_path.exists():
        raise SystemExit(f"missing synthetic input: {src_path}")
    out_path = ROOT / args.output
    out_path.parent.mkdir(parents=True, exist_ok=True)

    decon, eval_sets = load_eval_texts()

    # existing sources (normalized) to avoid dupes with real training rows
    existing_src: set[str] = set()
    ex_path = ROOT / args.existing
    if ex_path.exists():
        with ex_path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    existing_src.add(norm(json.loads(line)["source"]))
    print("existing train sources:", len(existing_src), flush=True)

    reasons: Counter[str] = Counter()
    by_lang_in: Counter[str] = Counter()
    by_lang_out: Counter[str] = Counter()
    seen: set[tuple[str, str]] = set()
    total = kept = 0

    with src_path.open(encoding="utf-8") as fin, out_path.open("w", encoding="utf-8") as fout:
        for line in fin:
            line = line.strip()
            if not line:
                continue
            total += 1
            try:
                raw = json.loads(line)
            except Exception:
                reasons["bad_json"] += 1
                continue
            by_lang_in[raw.get("src_lang", "?")] += 1
            ok, reason, out_line, key = check_record(json.dumps(raw, ensure_ascii=False))
            if not ok:
                reasons[reason] += 1
                continue
            r = json.loads(out_line)
            if norm(r["source"]) in existing_src:
                reasons["dup_of_real_train"] += 1
                continue
            if decon.is_contaminated(r["source"]) or decon.is_contaminated(r["target"]):
                reasons["decontam_eval"] += 1
                continue
            k = (norm(r["source"]), norm(r["target"]))
            if k in seen:
                reasons["duplicate"] += 1
                continue
            seen.add(k)
            by_lang_out[r.get("src_lang", "?")] += 1
            fout.write(out_line + "\n")
            kept += 1
            if kept % 20000 == 0:
                print(f"  kept {kept} / seen {total}", flush=True)

    def rel(p: Path) -> str:
        try:
            return str(p.relative_to(ROOT))
        except ValueError:
            return str(p)

    summary = {
        "input": rel(src_path),
        "output": rel(out_path),
        "total": total,
        "kept": kept,
        "dropped": total - kept,
        "keep_pct": round(kept / total * 100, 2) if total else 0.0,
        "by_lang_in": dict(by_lang_in),
        "by_lang_out": dict(by_lang_out),
        "reasons": dict(reasons.most_common()),
        "eval_decontam_sets": eval_sets,
    }
    sp = ROOT / "data/processed/synthetic_clean_summary.json"
    sp.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
