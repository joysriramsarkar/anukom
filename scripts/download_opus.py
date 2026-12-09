#!/usr/bin/env python3
"""Download OPUS en→bn corpora listed in data/manifests/sources.yaml.

Examples:
  python scripts/download_opus.py --priority P0
  python scripts/download_opus.py --ids opus_wikimatrix,opus_tatoeba
  python scripts/download_opus.py --priority P0 --keep-zip

Files land in data/raw/opus/<Name>/ and are extracted in place.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "manifests" / "sources.yaml"
OUT = ROOT / "data" / "raw" / "opus"


def load_catalog() -> dict:
    with CATALOG.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def curl(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "curl",
        "-L",
        "--fail",
        "--retry",
        "5",
        "--retry-delay",
        "3",
        "--retry-all-errors",
        "-C",
        "-",
        "--no-progress-meter",
        "-o",
        str(dest),
        url,
    ]
    print("  $", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def extract(zip_path: Path, dest: Path) -> list[str]:
    names: list[str] = []
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            # Guard against zip-slip.
            target = (dest / info.filename).resolve()
            if not str(target).startswith(str(dest.resolve())):
                raise RuntimeError(f"unsafe zip member: {info.filename}")
            zf.extract(info, dest)
            names.append(info.filename)
    return names


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--priority", default="P0", help="P0, P1, P2 or all")
    ap.add_argument("--ids", default=None, help="comma-separated catalogue ids")
    ap.add_argument("--keep-zip", action="store_true")
    ap.add_argument("--sha256", action="store_true")
    args = ap.parse_args()

    data = load_catalog()
    wanted = set(args.ids.split(",")) if args.ids else None
    todo = []
    for s in data["sources"]:
        if not s.get("url"):
            continue
        if s.get("kind") not in {"parallel", "eval"}:
            continue
        if wanted is not None and s["id"] not in wanted:
            continue
        if wanted is None and args.priority != "all" and s.get("priority") != args.priority:
            continue
        todo.append(s)

    if not todo:
        print("nothing selected")
        return

    total = sum((s.get("size_mb") or 0) for s in todo)
    print(f"selected {len(todo)} corpora, ~{total / 1024:.2f} GB compressed")

    OUT.mkdir(parents=True, exist_ok=True)
    report = []
    for s in todo:
        name = s.get("name", s["id"]).split(" (")[0].replace(" ", "-")
        dest = OUT / name
        dest.mkdir(parents=True, exist_ok=True)
        url = s["url"]
        filename = url.rsplit("/", 1)[-1]
        zip_path = dest / filename
        print(f"\n[{s['id']}] {url}")
        if zip_path.exists() and zip_path.stat().st_size > 0 and zipfile.is_zipfile(zip_path):
            print(f"  exists: {zip_path} ({zip_path.stat().st_size / 1e6:.1f} MB)")
        else:
            if zip_path.exists():
                print(f"  partial/invalid zip ({zip_path.stat().st_size / 1e6:.1f} MB), resuming")
            curl(url, zip_path)
        names = extract(zip_path, dest)
        rec = {
            "id": s["id"],
            "url": url,
            "zip": str(zip_path.relative_to(ROOT)),
            "files": names,
            "zip_bytes": zip_path.stat().st_size,
            "license": s.get("license"),
            "license_tier": s.get("license_tier"),
            "downloaded_at": datetime.now(timezone.utc).isoformat(),
        }
        if args.sha256:
            print("  sha256…", flush=True)
            rec["sha256"] = sha256(zip_path)
        (dest / "MANIFEST.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        if not args.keep_zip:
            zip_path.unlink()
            rec["zip_removed"] = True
        report.append(rec)
        print(f"  ok: {', '.join(names)}")

    (OUT / "download_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\ndone · {len(report)} corpora · report: {OUT / 'download_report.json'}")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        print(f"download failed: {e}", file=sys.stderr)
        sys.exit(1)
