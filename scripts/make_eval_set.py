#!/usr/bin/env python3
"""Build aligned evaluation JSONL files from downloaded FLORES+/IN22 data."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGS = {"en": "eng_Latn", "zh": "cmn_Hans", "ja": "jpn_Jpan", "ko": "kor_Hang"}


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def flores(data_dir: Path, out_dir: Path, max_rows: int = 0) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for split in ("dev", "devtest"):
        bn_path = data_dir / split / "ben_Beng.jsonl"
        if not bn_path.exists():
            print(f"missing {bn_path}")
            continue
        bn_rows = read_jsonl(bn_path)
        bn_by_id = {r.get("id", i): r["text"] for i, r in enumerate(bn_rows)}
        for short, code in LANGS.items():
            src_path = data_dir / split / f"{code}.jsonl"
            if not src_path.exists():
                print(f"missing {src_path}")
                continue
            src_rows = read_jsonl(src_path)
            out_path = out_dir / f"flores_{short}_{split}.jsonl"
            n = 0
            with out_path.open("w", encoding="utf-8") as f:
                for i, r in enumerate(src_rows):
                    key = r.get("id", i)
                    if key not in bn_by_id:
                        continue
                    f.write(
                        json.dumps(
                            {
                                "id": f"flores-{split}-{short}-{key}",
                                "src_lang": short,
                                "tgt_lang": "bn",
                                "source": r["text"],
                                "target": bn_by_id[key],
                                "split": split,
                                "provenance": "flores_plus",
                                "license": "CC-BY-SA-4.0",
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    n += 1
                    if max_rows and n >= max_rows:
                        break
            print(f"{out_path}: {n} pairs")


def in22(data_dir: Path, out_dir: Path, max_rows: int = 0) -> None:
    import pandas as pd

    out_dir.mkdir(parents=True, exist_ok=True)
    for p in sorted(data_dir.glob("**/*.parquet")):
        df = pd.read_parquet(p)
        cols = {c.lower(): c for c in df.columns}
        src_col = next(
            (cols[c] for c in ("eng_latn", "en", "eng", "english", "source", "src") if c in cols),
            None,
        )
        tgt_col = next(
            (cols[c] for c in ("ben_beng", "bn", "ben", "bengali", "target", "tgt") if c in cols),
            None,
        )
        if not src_col or not tgt_col:
            print(f"{p}: columns={list(df.columns)} (no en/bn pair; skipped)")
            continue
        # One combined file per benchmark (Gen / Conv).
        bench = p.parent.parent.name if p.parent.name == "data" else p.parent.name
        out_path = out_dir / f"{bench}.jsonl"
        n = 0
        mode = "w"
        with out_path.open(mode, encoding="utf-8") as f:
            for i, row in df.iterrows():
                src = row[src_col]
                tgt = row[tgt_col]
                if not isinstance(src, str) or not isinstance(tgt, str):
                    continue
                f.write(
                    json.dumps(
                        {
                            "id": f"{bench}-{i}",
                            "src_lang": "en",
                            "tgt_lang": "bn",
                            "source": src,
                            "target": tgt,
                            "split": "test",
                            "provenance": bench,
                            "license": "AI4Bharat terms",
                            "domain": row.get("domain", None),
                            "topic": row.get("topic", None),
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                n += 1
                if max_rows and n >= max_rows:
                    break
        print(f"{out_path}: {n} pairs")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--flores-dir", default="data/eval/flores")
    ap.add_argument("--in22-dir", default="data/eval")
    ap.add_argument("--out", default="data/eval")
    ap.add_argument("--max-rows", type=int, default=0)
    args = ap.parse_args()

    out = ROOT / args.out
    flores(ROOT / args.flores_dir, out, args.max_rows)
    in22(ROOT / args.in22_dir, out, args.max_rows)


if __name__ == "__main__":
    main()
