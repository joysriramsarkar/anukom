#!/usr/bin/env python3
"""Read the Anukom data catalog and print a human-readable status table.

Usage:
  python scripts/catalog.py                 # terminal summary
  python scripts/catalog.py --markdown      # markdown table (for DOWNLOADS.md)
  python scripts/catalog.py --big           # only >= 1 GB entries
  python scripts/catalog.py --status P0
  python scripts/catalog.py --set ID STATUS # update status in sources.yaml
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "manifests" / "sources.yaml"


def load() -> dict:
    with CATALOG.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def save(data: dict) -> None:
    with CATALOG.open("w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False, width=120)


def fmt_size(mb: float | int | None) -> str:
    if mb is None:
        return "—"
    mb = float(mb)
    if mb >= 1024:
        return f"{mb / 1024:.1f} GB"
    return f"{mb:.1f} MB"


def fmt_pairs(n: int | None) -> str:
    if n is None:
        return "—"
    return f"{n:,}"


def local_size_mb(path: str) -> float:
    p = ROOT / path
    if not p.exists():
        return 0.0
    total = 0
    for dirpath, _, filenames in os.walk(p):
        for name in filenames:
            try:
                total += (Path(dirpath) / name).stat().st_size
            except OSError:
                pass
    return total / 1e6


def rows(data: dict, status: str | None = None, big_only: bool = False):
    for s in data["sources"]:
        if status and s.get("priority") != status and s.get("status") != status:
            continue
        if big_only and (s.get("size_mb") or 0) < 1024:
            continue
        yield s


def print_markdown(data: dict, status: str | None, big_only: bool) -> None:
    print(f"# Anukom — Data download list\n")
    print(f"_Updated: {data.get('updated', '—')}_\n")
    print("## Priority summary\n")
    print("| Priority | Sources | Total archive size |")
    print("|---|---:|---:|")
    for p in ["P0", "P1", "P2"]:
        ss = [s for s in data["sources"] if s.get("priority") == p]
        total = sum((s.get("size_mb") or 0) for s in ss)
        print(f"| {p} | {len(ss)} | {fmt_size(total)} |")
    print()

    print("## Catalog\n")
    print("| ID | Name | Kind | Langs | Pairs | Archive | License | Tier | Priority | Status | Local |")
    print("|---|---|---|---|---:|---:|---|---|---|---|---|")
    for s in rows(data, status, big_only):
        langs = ", ".join(s.get("langs") or [])
        lic = (s.get("license") or "—").replace("|", "/")
        print(
            f"| `{s['id']}` | {s.get('name', '')} | {s.get('kind', '')} | {langs} | "
            f"{fmt_pairs(s.get('pairs'))} | {fmt_size(s.get('size_mb'))} | {lic} | "
            f"{s.get('license_tier', '—')} | {s.get('priority', '—')} | {s.get('status', '—')} | "
            f"`{s.get('local', '—')}` |"
        )
    print()
    print("## Notes\n")
    for s in rows(data, status, big_only):
        if s.get("notes"):
            print(f"- **{s['id']}** — {s['notes']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--big", action="store_true")
    ap.add_argument("--status", default=None)
    ap.add_argument("--set", nargs=2, metavar=("ID", "STATUS"))
    ap.add_argument("--refresh", action="store_true", help="update status from local directory sizes")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    data = load()

    if args.refresh:
        for s in data["sources"]:
            local = s.get("local")
            if not local or s.get("status") in {"blocked", "skipped"}:
                continue
            have = local_size_mb(local)
            expected = s.get("size_mb") or 0
            if have <= 0:
                continue
            if expected and have >= expected * 0.8:
                s["status"] = "downloaded"
            else:
                s["status"] = "partial"
        save(data)
        print("statuses refreshed")
        return

    if args.set:
        sid, new_status = args.set
        for s in data["sources"]:
            if s["id"] == sid:
                s["status"] = new_status
                save(data)
                print(f"{sid} -> {new_status}")
                return
        raise SystemExit(f"unknown id: {sid}")

    if args.json:
        for s in rows(data, args.status, args.big):
            s["local_size_mb"] = round(local_size_mb(s.get("local", "")), 1)
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return

    if args.markdown:
        print_markdown(data, args.status, args.big)
        return

    total = sum((s.get("size_mb") or 0) for s in data["sources"])
    print(f"Anukom catalog · {len(data['sources'])} sources · archive total {fmt_size(total)}")
    for p in ["P0", "P1", "P2"]:
        ss = [s for s in data["sources"] if s.get("priority") == p]
        print(f"  {p}: {len(ss):2d} sources, {fmt_size(sum((s.get('size_mb') or 0) for s in ss))}")
    print()
    for s in rows(data, args.status, args.big):
        have = local_size_mb(s.get("local", ""))
        print(
            f"{s.get('priority', '—'):2s} {s['id']:24s} {fmt_size(s.get('size_mb')):>9s} "
            f"{s.get('status', '—'):11s} local={fmt_size(have):>9s}  {s.get('name', '')}"
        )


if __name__ == "__main__":
    main()
