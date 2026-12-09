#!/usr/bin/env python3
"""Clean OPUS zh/ja/ko → bn corpora into Anukom JSONL.

Output: data/interim/opus_cjk/<src>_<Corpus>.jsonl
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anukom.data.clean import FilterConfig, filter_pair
from anukom.data.dedup import pair_hash
from anukom.data.normalize import normalize_text

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "opus_cjk"
OUT = ROOT / "data" / "interim" / "opus_cjk"

LICENSE = {
    "CCMatrix": ("unknown / web-mined", "unknown"),
    "MultiCCAligned": ("unknown / web-mined", "unknown"),
    "OpenSubtitles": ("unknown / source-dependent", "unknown"),
    "XLEnt": ("CC-BY-4.0 (verify)", "attribution"),
    "WikiMatrix": ("CC-BY-SA-4.0", "sharealike"),
    "ALT": ("CC-BY-4.0", "attribution"),
    "TED2020": ("CC-BY-NC-ND-4.0", "nc"),
    "KDE4": ("GPL (verify)", "sharealike"),
}
DOMAIN = {
    "CCMatrix": "web", "MultiCCAligned": "web", "OpenSubtitles": "conversation",
    "XLEnt": "mixed", "WikiMatrix": "encyclopedic", "ALT": "news",
    "TED2020": "speech", "KDE4": "software",
}


def src_hash(text: str) -> int:
    return int.from_bytes(hashlib.blake2b(text.strip().casefold().encode("utf-8"), digest_size=8).digest(), "big")


def find_pair(corpus_dir: Path, src: str) -> tuple[Path, Path] | None:
    for bn in sorted(corpus_dir.glob("*.bn")):
        other = bn.with_suffix(f".{src}")
        if other.exists():
            return other, bn
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-per-corpus", type=int, default=0)
    args = ap.parse_args()

    cfg = FilterConfig()
    OUT.mkdir(parents=True, exist_ok=True)
    summary = []

    for src in ("zh", "ja", "ko"):
        for corpus_dir in sorted((RAW / f"{src}-bn").glob("*")):
            pair = find_pair(corpus_dir, src)
            if not pair:
                print(f"skip {corpus_dir}: no .{src}/.bn pair")
                continue
            src_path, bn_path = pair
            corpus = corpus_dir.name
            lic, tier = LICENSE.get(corpus, ("unknown", "unknown"))
            print(f"\n[{src}→bn] {corpus}  {src_path.name} + {bn_path.name}")
            reasons: Counter[str] = Counter()
            seen_src: set[int] = set()
            seen_pair: set[int] = set()
            kept = 0

            out_path = OUT / f"{src}_{corpus}.jsonl"
            with out_path.open("wb") as fout:
                import orjson

                with src_path.open(encoding="utf-8", errors="replace") as fs, bn_path.open(
                    encoding="utf-8", errors="replace"
                ) as fb:
                    for i, (s_raw, t_raw) in enumerate(zip(fs, fb)):
                        if args.max_per_corpus and kept >= args.max_per_corpus:
                            break
                        s = normalize_text(s_raw)
                        t = normalize_text(t_raw)
                        ok, reason = filter_pair(s, t, src_lang=src, tgt_lang="bn", cfg=cfg)
                        if not ok:
                            reasons[reason] += 1
                            continue
                        key = src_hash(s)
                        if key in seen_src:
                            reasons["duplicate_source"] += 1
                            continue
                        seen_src.add(key)
                        ph = pair_hash(s, t)
                        if ph in seen_pair:
                            reasons["duplicate"] += 1
                            continue
                        seen_pair.add(ph)
                        kept += 1
                        rec = {
                            "id": f"opus-{src}-{corpus.lower()}-{i}",
                            "src_lang": src,
                            "tgt_lang": "bn",
                            "source": s,
                            "target": t,
                            "domain": DOMAIN.get(corpus, "mixed"),
                            "style": "simple",
                            "provenance": "public_bitext",
                            "license": lic,
                            "license_tier": tier,
                            "corpus": corpus,
                            "split": "train",
                        }
                        fout.write(orjson.dumps(rec, option=orjson.OPT_APPEND_NEWLINE))
                        if kept % 200_000 == 0:
                            print(f"  kept {kept:,}", flush=True)

            rec = {
                "src": src, "corpus": corpus, "kept": kept,
                "rejected": dict(reasons.most_common(20)),
                "license": lic, "license_tier": tier,
                "output": str(out_path.relative_to(ROOT)),
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            summary.append(rec)
            print(f"  -> {kept:,} pairs")

    (OUT / "_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDONE: {sum(r['kept'] for r in summary):,} pairs across {len(summary)} corpora")


if __name__ == "__main__":
    main()
