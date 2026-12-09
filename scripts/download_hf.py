#!/usr/bin/env python3
"""Download selected files from a Hugging Face dataset repo.

Examples:
  # Samanantar bn (public, ~1.2 GB)
  python scripts/download_hf.py --repo ai4bharat/samanantar \
      --patterns "bn/*.parquet" --out data/raw/samanantar

  # FLORES+ selected languages (gated: needs `hf auth login`)
  python scripts/download_hf.py --repo openlanguagedata/flores_plus \
      --patterns "dev/eng_Latn.jsonl,dev/ben_Beng.jsonl,devtest/eng_Latn.jsonl,devtest/ben_Beng.jsonl" \
      --out data/eval/flores

Gated repos require a token with access to the dataset:
  hf auth login
or
  export HF_TOKEN=hf_xxx
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from huggingface_hub import snapshot_download
from huggingface_hub.errors import GatedRepoError, RepositoryNotFoundError

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--patterns", required=True, help="comma-separated allow_patterns")
    ap.add_argument("--out", required=True)
    ap.add_argument("--token", default=os.environ.get("HF_TOKEN"))
    ap.add_argument("--revision", default="main")
    args = ap.parse_args()

    patterns = [p.strip() for p in args.patterns.split(",") if p.strip()]
    out = (ROOT / args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    print(f"repo: {args.repo}")
    print(f"patterns: {patterns}")
    print(f"out: {out}")

    try:
        path = snapshot_download(
            repo_id=args.repo,
            repo_type="dataset",
            revision=args.revision,
            allow_patterns=patterns,
            local_dir=str(out),
            token=args.token,
            max_workers=4,
        )
    except GatedRepoError:
        print(
            "\nGATED DATASET: log in and accept the terms on the dataset page, then retry.\n"
            f"  https://huggingface.co/datasets/{args.repo}\n"
            "  hf auth login   (or export HF_TOKEN=hf_xxx)",
            file=sys.stderr,
        )
        raise SystemExit(2)
    except RepositoryNotFoundError:
        print(f"\nRepository not found or no access: {args.repo}", file=sys.stderr)
        raise SystemExit(3)

    files = []
    total = 0
    for p in out.rglob("*"):
        if p.is_file():
            size = p.stat().st_size
            total += size
            files.append({"path": str(p.relative_to(out)), "bytes": size})
    rec = {
        "repo": args.repo,
        "repo_type": "dataset",
        "revision": args.revision,
        "patterns": patterns,
        "path": str(path),
        "files": files,
        "total_bytes": total,
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
    }
    (out / "HF_MANIFEST.json").write_text(
        json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"done: {len(files)} files, {total / 1e6:.1f} MB -> {out}")


if __name__ == "__main__":
    main()
