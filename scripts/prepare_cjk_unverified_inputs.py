#!/usr/bin/env python3
"""Flatten the pending AI-generated CJK→Bengali chunks into JSONL inputs
for the Gemini Decisions verifier.

Sources (all under `data/unified/unverified_chunks/`):
- `bn_ja_arena_merged/*.json` -> `ja_bn_arena_merged.jsonl`
- `bn_ja_batches/*.json`       -> `ja_bn_batches.jsonl`
- `bn_ko/*.json`               -> `ko_bn_chunks.jsonl`

The verifier expects `source` (ja/ko) and `target` (bn) fields. Original row
fields are preserved, and text is NFC-normalized with precomposed Bengali
nukta letters (`য়/ড়/ঢ়`). No license claim is added: provenance is recorded as
`ai_generated_prompted` pending provider-terms review.
"""
from __future__ import annotations

import collections
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = ROOT / "data/unified/unverified_chunks"
OUT_DIR = ROOT / "data/unified/verification_large/cjk_unverified/inputs"
MANIFEST = ROOT / "data/unified/verification_large/cjk_unverified/inputs_manifest.json"

SPECS = [
    {
        "dataset": "bn_ja_arena_merged",
        "out_name": "ja_bn_arena_merged",
        "src_lang": "ja",
        "src_field": "ja",
    },
    {
        "dataset": "bn_ja_batches",
        "out_name": "ja_bn_batches",
        "src_lang": "ja",
        "src_field": "ja",
    },
    {
        "dataset": "bn_ko",
        "out_name": "ko_bn_chunks",
        "src_lang": "ko",
        "src_field": "ko",
    },
]

WS_RE = re.compile(r"\s+")
DECOMPOSED_NUKTA_RE = re.compile("[\u09a1\u09a2\u09af]\u09bc")


def normalize(text: object) -> tuple[str, int]:
    raw = str(text or "")
    t = unicodedata.normalize("NFC", raw).strip()
    replacements = 0
    for old, new in (
        ("\u09a1\u09bc", "\u09dc"),
        ("\u09a2\u09bc", "\u09dd"),
        ("\u09af\u09bc", "\u09df"),
    ):
        replacements += t.count(old)
        t = t.replace(old, new)
    t = WS_RE.sub(" ", t)
    return t, replacements


def load_chunk(path: Path) -> list[dict]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(obj, dict):
        for key in ("rows", "pairs", "data"):
            if key in obj and isinstance(obj[key], list):
                return obj[key]
        raise ValueError(f"unrecognized chunk object in {path}")
    if isinstance(obj, list):
        return obj
    raise ValueError(f"unexpected JSON type in {path}: {type(obj).__name__}")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict] = {}
    for spec in SPECS:
        src_dir = SRC_ROOT / spec["dataset"]
        files = sorted(src_dir.glob("*.json"))
        if not files:
            raise RuntimeError(f"no .json chunks in {src_dir}")
        out_path = OUT_DIR / f"{spec['out_name']}.jsonl"
        n = 0
        nukta_repairs = 0
        missing_src = 0
        missing_tgt = 0
        ids_seen: set[str] = set()
        dup_ids = 0
        keys: set[str] = set()
        with out_path.open("w", encoding="utf-8") as fout:
            for path in files:
                rows = load_chunk(path)
                for row in rows:
                    src, s_rep = normalize(row.get(spec["src_field"], ""))
                    tgt, t_rep = normalize(row.get("bn", ""))
                    nukta_repairs += s_rep + t_rep
                    if not src:
                        missing_src += 1
                    if not tgt:
                        missing_tgt += 1
                    if DECOMPOSED_NUKTA_RE.search(tgt):
                        raise RuntimeError(f"decomposed nukta remains in {path}")
                    rid = str(row.get("id", ""))
                    if rid in ids_seen:
                        dup_ids += 1
                    ids_seen.add(rid)
                    keys.update(row.keys())
                    out = dict(row)
                    out["source"] = src
                    out["target"] = tgt
                    out["src_lang"] = spec["src_lang"]
                    out["tgt_lang"] = "bn"
                    out["unified_source"] = spec["dataset"]
                    out["unified_chunk_file"] = str(path.relative_to(ROOT))
                    out["provenance_class"] = "ai_generated_prompted"
                    out["normalization"] = "NFC+precomposed_nukta"
                    fout.write(json.dumps(out, ensure_ascii=False) + "\n")
                    n += 1
        manifest[spec["out_name"]] = {
            "source_dataset": spec["dataset"],
            "source_files": len(files),
            "out_path": str(out_path.relative_to(ROOT)),
            "rows": n,
            "unique_ids": len(ids_seen),
            "duplicate_ids": dup_ids,
            "nukta_repairs": nukta_repairs,
            "missing_source": missing_src,
            "missing_target": missing_tgt,
            "src_lang": spec["src_lang"],
            "tgt_lang": "bn",
            "source_fields": sorted(keys),
            "provenance_class": "ai_generated_prompted",
        }
        print(f"{spec['out_name']}: {n:,} rows -> {out_path}", flush=True)

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"manifest -> {MANIFEST}")


if __name__ == "__main__":
    main()
