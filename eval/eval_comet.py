#!/usr/bin/env python3
"""COMET (wmt22-comet-da) evaluation on saved prediction JSONL files.

Each prediction row must have `source`, `target` (reference) and the column
holding the hypothesis (default `pred`; override with `--field`), and
optionally `src_lang`.

Examples:
  # single file, per-language breakdown
  python eval/eval_comet.py --set nllb_en=reports/preds/nllb_ct2_flores_en.jsonl

  # several systems; restrict to ids present in another file (fair subset)
  python eval/eval_comet.py \
      --set "nllb=en:reports/preds/nllb_ct2_flores_en.jsonl:pred" \
      --set "mt5v2=kaggle/output-mt5-v2/predictions.jsonl:pred" \
      --ids-from kaggle/output-mt5-v2/predictions.jsonl

  # a custom hypothesis column (e.g. nllb LoRA eval files)
  python eval/eval_comet.py --field pred_lora_v2 \
      --set lora=reports/nllb_v2_local_eval_en100.jsonl

`--set` grammar: `LABEL[=FIELD:]PATH` or `LABEL=PATH` (field defaults to `--field`).
Results are printed and merged into `--out` (JSON).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE_CKPT_GLOB = (
    Path.home()
    / ".cache/huggingface/hub/models--Unbabel--wmt22-comet-da/snapshots/*/checkpoints/model.ckpt"
)


def resolve_checkpoint() -> str:
    snaps = sorted(str(p) for p in Path("/").glob(str(CACHE_CKPT_GLOB).lstrip("/")))
    if snaps:
        return snaps[-1]
    from comet import download_model

    return download_model("Unbabel/wmt22-comet-da", saving_directory=None)


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def parse_set(spec: str, default_field: str) -> tuple[str, Path, str]:
    if "=" not in spec:
        raise SystemExit(f"--set expects LABEL=PATH[:FIELD], got {spec!r}")
    label, rhs = spec.split("=", 1)
    field = default_field
    # PATH[:FIELD] — a trailing ':name' is a field only when it does not look like a path
    head, sep, tail = rhs.rpartition(":")
    if sep and head and not tail.startswith("/") and ("/" not in tail):
        path_part, field = head, tail
    else:
        path_part = rhs
    p = Path(path_part)
    if not p.is_absolute():
        p = ROOT / p
    return label, p, field


def score_rows(model, rows, field, batch_size, gpus, accelerator):
    samples = [{"src": r["source"], "mt": r.get(field) or "", "ref": r["target"]} for r in rows]
    out = model.predict(
        samples,
        batch_size=batch_size,
        gpus=gpus,
        accelerator=accelerator,
        progress_bar=False,
    )
    return float(out["system_score"]), [float(s) for s in out["scores"]], out["system_score"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", action="append", required=True, help="LABEL=PATH[:FIELD]")
    ap.add_argument("--field", default="pred", help="default hypothesis column")
    ap.add_argument("--ids-from", default=None, help="restrict all sets to ids present in this file")
    ap.add_argument("--limit", type=int, default=0, help="use only the first N rows of each set")
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--gpus", type=int, default=0)
    ap.add_argument("--device", default="auto", choices=["auto", "cpu", "gpu"])
    ap.add_argument("--out", default="reports/comet_results.json")
    args = ap.parse_args()

    ids = None
    if args.ids_from:
        p = Path(args.ids_from)
        if not p.is_absolute():
            p = ROOT / p
        ids = {r["id"] for r in load_jsonl(p) if "id" in r}

    ckpt = resolve_checkpoint()
    print(f"[comet] checkpoint: {ckpt}", file=sys.stderr)
    from comet import load_from_checkpoint

    model = load_from_checkpoint(ckpt)

    accelerator = args.device
    gpus = args.gpus if args.gpus > 0 else (1 if args.device in ("auto", "gpu") else 0)
    if args.device == "cpu":
        gpus, accelerator = 0, "cpu"

    results = {}
    out_path = ROOT / args.out
    if out_path.exists():
        try:
            results = json.loads(out_path.read_text(encoding="utf-8"))
        except Exception:
            results = {}

    for spec in args.set:
        label, path, field = parse_set(spec, args.field)
        rows = load_jsonl(path)
        if ids is not None:
            rows = [r for r in rows if r.get("id") in ids]
        if args.limit:
            rows = rows[: args.limit]
        if not rows:
            print(f"[skip] {label}: no rows", file=sys.stderr)
            continue
        by_lang = defaultdict(list)
        for r in rows:
            by_lang[r.get("src_lang") or "all"].append(r)

        entry = {"path": str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path), "field": field, "n": len(rows), "system": None, "by_lang": {}}
        for lang in sorted(by_lang):
            srows = by_lang[lang]
            sys_score, scores, _ = score_rows(model, srows, field, args.batch, gpus, accelerator)
            entry["by_lang"][lang] = {"n": len(srows), "comet": round(sys_score, 4)}
            print(f"{label:24s} {lang:4s} n={len(srows):4d}  COMET={sys_score:.4f}", flush=True)
        if len(by_lang) > 1 or "all" in by_lang:
            # pooled score across all languages (micro average of segment scores)
            sys_score, scores, _ = score_rows(model, rows, field, args.batch, gpus, accelerator)
            entry["system"] = round(sys_score, 4)
            print(f"{label:24s} ALL  n={len(rows):4d}  COMET={sys_score:.4f}", flush=True)
        else:
            lang = next(iter(entry["by_lang"]))
            entry["system"] = entry["by_lang"][lang]["comet"]
        entry["ids_from"] = str(args.ids_from) if args.ids_from else None
        results[label] = entry
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"[comet] results -> {out_path}")


if __name__ == "__main__":
    main()
