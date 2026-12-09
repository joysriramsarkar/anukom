#!/usr/bin/env python3
"""Download selected OPUS zh/ja/ko → bn corpora.

Output: data/raw/opus_cjk/<src>-bn/<Corpus>/
"""

from __future__ import annotations

import json
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "opus_cjk"

CORPORA = [
    # Chinese → Bengali
    ("zh", "CCMatrix", "https://object.pouta.csc.fi/OPUS-CCMatrix/v1/moses/bn-zh.txt.zip"),
    ("zh", "XLEnt", "https://object.pouta.csc.fi/OPUS-XLEnt/v1.2/moses/bn-zh.txt.zip"),
    ("zh", "WikiMatrix", "https://object.pouta.csc.fi/OPUS-WikiMatrix/v1/moses/bn-zh.txt.zip"),
    ("zh", "ALT", "https://object.pouta.csc.fi/OPUS-ALT/v20191206/moses/bn-zh.txt.zip"),
    ("zh", "TED2020", "https://object.pouta.csc.fi/OPUS-TED2020/v1/moses/bn-zh.txt.zip"),
    # Japanese → Bengali
    ("ja", "MultiCCAligned", "https://object.pouta.csc.fi/OPUS-MultiCCAligned/v1.1/moses/bn-ja.txt.zip"),
    ("ja", "OpenSubtitles", "https://object.pouta.csc.fi/OPUS-OpenSubtitles/v2024/moses/bn-ja.txt.zip"),
    ("ja", "XLEnt", "https://object.pouta.csc.fi/OPUS-XLEnt/v1.2/moses/bn-ja.txt.zip"),
    ("ja", "CCMatrix", "https://object.pouta.csc.fi/OPUS-CCMatrix/v1/moses/bn-ja.txt.zip"),
    ("ja", "WikiMatrix", "https://object.pouta.csc.fi/OPUS-WikiMatrix/v1/moses/bn-ja.txt.zip"),
    ("ja", "KDE4", "https://object.pouta.csc.fi/OPUS-KDE4/v2/moses/bn-ja.txt.zip"),
    ("ja", "ALT", "https://object.pouta.csc.fi/OPUS-ALT/v20191206/moses/bn-ja.txt.zip"),
    ("ja", "TED2020", "https://object.pouta.csc.fi/OPUS-TED2020/v1/moses/bn-ja.txt.zip"),
    # Korean → Bengali
    ("ko", "OpenSubtitles", "https://object.pouta.csc.fi/OPUS-OpenSubtitles/v2024/moses/bn-ko.txt.zip"),
    ("ko", "MultiCCAligned", "https://object.pouta.csc.fi/OPUS-MultiCCAligned/v1.1/moses/bn-ko.txt.zip"),
    ("ko", "CCMatrix", "https://object.pouta.csc.fi/OPUS-CCMatrix/v1/moses/bn-ko.txt.zip"),
    ("ko", "XLEnt", "https://object.pouta.csc.fi/OPUS-XLEnt/v1.2/moses/bn-ko.txt.zip"),
    ("ko", "KDE4", "https://object.pouta.csc.fi/OPUS-KDE4/v2/moses/bn-ko.txt.zip"),
    ("ko", "WikiMatrix", "https://object.pouta.csc.fi/OPUS-WikiMatrix/v1/moses/bn-ko.txt.zip"),
    ("ko", "TED2020", "https://object.pouta.csc.fi/OPUS-TED2020/v1/moses/bn-ko.txt.zip"),
]


def curl(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "curl", "-L", "--fail", "--retry", "5", "--retry-delay", "3",
        "--retry-all-errors", "-C", "-", "--no-progress-meter", "-o", str(dest), url,
    ]
    print("  $", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def extract(zip_path: Path, dest: Path) -> list[str]:
    names = []
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            target = (dest / info.filename).resolve()
            if not str(target).startswith(str(dest.resolve())):
                raise RuntimeError(f"unsafe zip member: {info.filename}")
            zf.extract(info, dest)
            names.append(info.filename)
    return names


def main() -> None:
    report = []
    for src, corpus, url in CORPORA:
        dest = OUT / f"{src}-bn" / corpus
        dest.mkdir(parents=True, exist_ok=True)
        zip_path = dest / url.rsplit("/", 1)[-1]
        print(f"\n[{src}→bn] {corpus}")
        if zip_path.exists() and zipfile.is_zipfile(zip_path):
            print(f"  exists: {zip_path.name} ({zip_path.stat().st_size / 1e6:.1f} MB)")
        else:
            curl(url, zip_path)
        names = extract(zip_path, dest)
        rec = {
            "src": src, "corpus": corpus, "url": url,
            "files": names, "zip_bytes": zip_path.stat().st_size,
            "downloaded_at": datetime.now(timezone.utc).isoformat(),
        }
        (dest / "MANIFEST.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        report.append(rec)
        print(f"  ok: {', '.join(names)}")

    (OUT / "download_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDONE {len(report)} corpora -> {OUT}")


if __name__ == "__main__":
    main()
