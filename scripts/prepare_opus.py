#!/usr/bin/env python3
"""Convert extracted OPUS en→bn Moses files into cleaned Anukom JSONL.

OPUS layout after extraction:
  data/raw/opus/<Corpus>-en-bn/<Corpus>.bn-en.en
  data/raw/opus/<Corpus>-en-bn/<Corpus>.bn-en.bn

Output:
  data/interim/opus/<Corpus>.jsonl
  data/interim/opus/_summary.json

Usage:
  python scripts/prepare_opus.py --max-pairs 20000   # quick smoke test
  python scripts/prepare_opus.py                     # all corpora
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anukom.data.clean import FilterConfig, filter_pair
from anukom.data.dedup import dedupe
from anukom.data.io import write_jsonl
from anukom.data.normalize import normalize_text

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "opus"
OUT = ROOT / "data" / "interim" / "opus"
CATALOG = ROOT / "data" / "manifests" / "sources.yaml"

DOMAIN = {
    "OpenSubtitles": "conversation",
    "WikiMatrix": "encyclopedic",
    "GNOME": "software",
    "KDE4": "software",
    "Ubuntu": "software",
    "TED2020": "speech",
    "GlobalVoices": "news",
    "ALT": "news",
    "Anuvaad": "mixed",
    "CCAligned": "web",
    "Tatoeba": "daily",
    "QED": "education",
    "CCMatrix": "web",
    "NLLB": "web",
}


def load_licenses() -> dict[str, dict]:
    with CATALOG.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    out = {}
    for s in data["sources"]:
        name = s.get("name") or ""
        keys = {
            name.split(" (")[0],
            name.replace(" en-bn", "").split(" (")[0],
            s.get("id", ""),
        }
        for key in keys:
            if key:
                out[key] = s
    return out


def find_pairs(corpus_dir: Path) -> tuple[Path, Path] | None:
    ens = sorted(corpus_dir.glob("*.en"))
    # Exclude variants such as .en.gz; OPUS moses uses plain .en.
    for en in ens:
        bn = en.with_suffix(".bn")
        if bn.exists():
            return en, bn
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-pairs", type=int, default=0, help="0 = no limit")
    ap.add_argument("--lid", action="store_true", help="run fastText language ID (slow)")
    ap.add_argument("--min-ratio", type=float, default=0.5)
    ap.add_argument("--max-ratio", type=float, default=2.0)
    args = ap.parse_args()

    lid = None
    if args.lid:
        from anukom.data.langid import LangId

        lid = LangId()

    cfg = FilterConfig(min_ratio=args.min_ratio, max_ratio=args.max_ratio)
    licenses = load_licenses()
    OUT.mkdir(parents=True, exist_ok=True)

    summary = []
    for corpus_dir in sorted(p for p in RAW.iterdir() if p.is_dir()):
        pair = find_pairs(corpus_dir)
        if not pair:
            print(f"skip {corpus_dir.name}: no .en/.bn pair")
            continue
        en_path, bn_path = pair
        corpus = corpus_dir.name.replace("-en-bn", "")
        meta = licenses.get(corpus, {})
        domain = DOMAIN.get(corpus, "mixed")
        print(f"\n[{corpus}] {en_path.name} + {bn_path.name}")
        print(f"  license: {meta.get('license', '—')} ({meta.get('license_tier', '—')})")

        reasons: Counter[str] = Counter()
        kept = 0
        seen_src: set[int] = set()

        def src_key(text: str) -> int:
            import hashlib

            return int.from_bytes(
                hashlib.blake2b(text.strip().casefold().encode("utf-8"), digest_size=8).digest(), "big"
            )

        def rows():
            nonlocal kept
            with en_path.open(encoding="utf-8", errors="replace") as fe, bn_path.open(
                encoding="utf-8", errors="replace"
            ) as fb:
                for i, (src, tgt) in enumerate(zip(fe, fb)):
                    if args.max_pairs and kept >= args.max_pairs:
                        break
                    src = normalize_text(src)
                    tgt = normalize_text(tgt)
                    ok, reason = filter_pair(src, tgt, src_lang="en", lid=lid, cfg=cfg)
                    if not ok:
                        reasons[reason] += 1
                        continue
                    # Cheap within-corpus exact-source guard before the pair deduper.
                    key = src_key(src)
                    if key in seen_src:
                        reasons["duplicate_source"] += 1
                        continue
                    seen_src.add(key)
                    kept += 1
                    if kept % 200_000 == 0:
                        print(f"  kept {kept:,}", flush=True)
                    yield {
                        "id": f"opus-{corpus.lower()}-{i}",
                        "src_lang": "en",
                        "tgt_lang": "bn",
                        "source": src,
                        "target": tgt,
                        "domain": domain,
                        "style": "simple",
                        "provenance": "public_bitext",
                        "license": meta.get("license"),
                        "license_tier": meta.get("license_tier"),
                        "corpus": corpus,
                        "split": "train",
                    }

        out_path = OUT / f"{corpus}.jsonl"
        n = write_jsonl(out_path, dedupe(rows()))
        rec = {
            "corpus": corpus,
            "kept": n,
            "rejected": dict(reasons.most_common()),
            "license": meta.get("license"),
            "license_tier": meta.get("license_tier"),
            "source_files": [en_path.name, bn_path.name],
            "output": str(out_path.relative_to(ROOT)),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        summary.append(rec)
        print(f"  -> {n:,} pairs, rejected {sum(reasons.values()):,}")

    (OUT / "_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    total = sum(r["kept"] for r in summary)
    print(f"\nDONE: {total:,} pairs across {len(summary)} corpora -> {OUT}")


if __name__ == "__main__":
    main()
