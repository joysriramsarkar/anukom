#!/usr/bin/env python3
"""Build the cleaned balanced SFT mix for the next Kaggle mT5 run.

Sources:
  - data/processed/train_v1_balanced_clean.jsonl  (script/length/whitened cleaned)
  - data/interim/bnja_train_sentences.jsonl       (curated ja->bn, new split)
Eval decontamination (13-gram, src+ref) against FLORES-200 dev/devtest (4 langs),
IN22-gen/conv, and the curated bn-ja dev/test splits.

Output (Kaggle dataset dir):
  kaggle/data-clean/train_v1_clean_mix.jsonl
  kaggle/data-clean/eval/flores_{en,zh,ja,ko}_200.jsonl
  kaggle/data-clean/dataset-metadata.json
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from anukom.data.decontaminate import Decontaminator  # noqa: E402

LANGS = ("en", "zh", "ja", "ko")


def load_rows(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clean", default="data/processed/train_v1_balanced_clean.jsonl")
    ap.add_argument("--curated", default="data/interim/bnja_train_sentences.jsonl",
                    help="curated bn-ja train sentences; pass '' to exclude")
    ap.add_argument("--out-dir", default="kaggle/data-clean")
    ap.add_argument("--out-name", default="train_v1_clean_mix.jsonl")
    ap.add_argument("--dataset-id", default="joysriramsarkar/anukom-data-clean")
    ap.add_argument("--dataset-title", default="Anukom cleaned balanced SFT mix (v2)")
    ap.add_argument("--en-cap", type=int, default=110_000)
    ap.add_argument("--synthetic", default="", help="cleaned synthetic JSONL (scripts/prepare_synthetic.py output)")
    ap.add_argument("--synth-cap", type=int, default=30_000, help="max synthetic rows per language")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    rng = random.Random(args.seed)
    clean = load_rows(ROOT / args.clean)
    curated = load_rows(ROOT / args.curated) if args.curated else []
    print("clean rows:", len(clean), Counter(r["src_lang"] for r in clean))
    print("curated rows:", len(curated), Counter(r.get("src_lang") for r in curated))

    # ---- decontamination index over every eval set we track ----
    eval_paths = sorted((ROOT / "data/eval").glob("flores200_*_dev*.jsonl"))
    eval_paths += [
        ROOT / "data/eval/in22_gen.jsonl",
        ROOT / "data/eval/in22_conv.jsonl",
        ROOT / "data/eval/bn_ja_goodquality_dev.jsonl",
        ROOT / "data/eval/bn_ja_goodquality_test.jsonl",
    ]
    eval_texts: list[str] = []
    for p in eval_paths:
        if not p.exists():
            print("skip missing eval:", p)
            continue
        for r in load_rows(p):
            eval_texts.append(r["source"])
            eval_texts.append(r["target"])
    print("eval sets:", len(eval_paths), "texts:", len(eval_texts))
    decon = Decontaminator(eval_texts, n=13)

    # ---- per-language selection ----
    by_lang: dict[str, list[dict]] = {l: [] for l in LANGS}
    for r in clean:
        by_lang.setdefault(r.get("src_lang", "en"), []).append(r)

    seen_pairs: set[tuple[str, str]] = set()
    seen_src: set[str] = set()
    selected: list[dict] = []
    stats: dict = {"dropped_decontam": Counter(), "dropped_dup": Counter(), "selected": Counter()}

    def norm(s: str) -> str:
        return " ".join(s.split()).lower()

    def add(r: dict, source_tag: str) -> None:
        key = (norm(r["source"]), norm(r["target"]))
        if key in seen_pairs or norm(r["source"]) in seen_src:
            stats["dropped_dup"][r.get("src_lang", "en")] += 1
            return
        if decon.is_contaminated(r["source"]) or decon.is_contaminated(r["target"]):
            stats["dropped_decontam"][r.get("src_lang", "en")] += 1
            return
        seen_pairs.add(key)
        seen_src.add(norm(r["source"]))
        selected.append({**r, "mix_source": source_tag})
        stats["selected"][r.get("src_lang", "en")] += 1

    en = by_lang.get("en", [])
    rng.shuffle(en)
    for r in en[: args.en_cap]:
        add(r, "train_v1_balanced_clean")
    for lang in ("zh", "ja", "ko"):
        rows = list(by_lang.get(lang, []))
        rng.shuffle(rows)
        for r in rows:
            add(r, "train_v1_balanced_clean")
    for r in curated:
        r2 = dict(r)
        r2.setdefault("src_lang", "ja")
        r2.setdefault("tgt_lang", "bn")
        add(r2, "bnja_goodquality_train")
    if args.synthetic:
        syn_rows = load_rows(ROOT / args.synthetic)
        print("synthetic rows:", len(syn_rows), Counter(r.get("src_lang") for r in syn_rows))
        by_syn: dict[str, list[dict]] = {}
        for r in syn_rows:
            by_syn.setdefault(r.get("src_lang", "ja"), []).append(r)
        for lang in ("ja", "ko", "zh"):
            rows = by_syn.get(lang, [])
            rng.shuffle(rows)
            for r in rows[: args.synth_cap]:
                add(r, "madlad_synthetic")

    rng.shuffle(selected)
    out_dir = ROOT / args.out_dir
    (out_dir / "eval").mkdir(parents=True, exist_ok=True)
    out_file = out_dir / args.out_name
    with out_file.open("w", encoding="utf-8") as f:
        for r in selected:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    for lang in LANGS:
        src = ROOT / f"kaggle/data-balanced/eval/flores_{lang}_200.jsonl"
        if src.exists():
            shutil.copy2(src, out_dir / "eval" / src.name)

    meta = {
        "title": args.dataset_title,
        "id": args.dataset_id,
        "licenses": [{"name": "other"}],
        "isPrivate": True,
        "description": (
            f"Anukom cleaned 4-language (en/zh/ja/ko -> bn) SFT mix: {len(selected)} rows from "
            f"{args.clean} (+ curated={bool(args.curated)}, synthetic={bool(args.synthetic)}), "
            "script/length/whitened filtered, exact-deduped inside the mix, 13-gram "
            f"decontaminated against FLORES-200/IN22/bn-ja eval, en capped at {args.en_cap}."
        ),
    }
    (out_dir / "dataset-metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    summary = {
        "out": str(out_file.relative_to(ROOT)),
        "source_corpus": args.clean,
        "curated": bool(args.curated),
        "synthetic": bool(args.synthetic),
        "rows": len(selected),
        "bytes": out_file.stat().st_size,
        "selected_by_lang": dict(stats["selected"]),
        "dropped_dup_by_lang": dict(stats["dropped_dup"]),
        "dropped_decontam_by_lang": dict(stats["dropped_decontam"]),
        "en_cap": args.en_cap,
        "seed": args.seed,
        "eval_sets_used_for_decontam": [str(p.relative_to(ROOT)) for p in eval_paths if p.exists()],
    }
    (ROOT / "data/processed/clean_mix_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
