#!/usr/bin/env python3
"""Build a markdown baseline report from prediction JSONL files."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import sacrebleu

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from anukom.data.entities import entity_ok
from anukom.data.normalize import bengali_ratio, length_ratio


def read(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main() -> None:
    files = sorted((ROOT / "reports" / "preds").glob("nllb_ct2_flores_*.jsonl"))
    if not files:
        raise SystemExit("no prediction files")

    lines = [
        "# Anukom — Baseline v0 (NLLB-200 distilled 600M, CT2 INT8)",
        "",
        "Model: `facebook/nllb-200-distilled-600M` → CTranslate2 INT8 · beam 4 · CPU",
        "",
        "| Lang | N | chrF++ | BLEU | Entity OK | Bengali script | Len ratio |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    examples = []
    for path in files:
        rows = read(path)
        preds = [r["pred"] for r in rows]
        refs = [r["target"] for r in rows]
        chrf = sacrebleu.corpus_chrf(preds, [refs], word_order=2).score
        bleu = sacrebleu.corpus_bleu(preds, [refs]).score
        ent = sum(1 for r in rows if entity_ok(r["source"], r["pred"])[0]) / len(rows)
        script = sum(1 for p in preds if bengali_ratio(p) >= 0.7) / len(rows)
        ratio = sum(
            length_ratio(r["source"], r["pred"], src_lang=r.get("src_lang")) for r in rows
        ) / len(rows)
        lang = path.stem.split("_")[-1]
        lines.append(
            f"| {lang} | {len(rows)} | {chrf:.2f} | {bleu:.2f} | {ent:.1%} | {script:.1%} | {ratio:.2f} |"
        )
        examples.append((lang, rows[:2]))

    lines += ["", "## Sample outputs", ""]
    for lang, rows in examples:
        lines.append(f"### {lang}")
        for r in rows:
            lines += [
                f"**SRC:** {r['source']}",
                "",
                f"**REF:** {r['target']}",
                "",
                f"**PRED:** {r['pred']}",
                "",
            ]

    out = ROOT / "reports" / "baseline_v0.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
