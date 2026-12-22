#!/usr/bin/env python3
"""Extract a high-quality gold pool from verified `by_quality` files.

Filters (all optional/streamable):
- quality allowlist (default: very_good);
- minimum decision confidence (rows without confidence dropped unless
  `--allow-missing-confidence`);
- QA flag allowlist (default: style-only `bengali_digits_target`,
  `ascii_quote_target`; every other flag drops the row);
- license track: `research` keeps everything; `release` keeps only the
  allowlisted licenses (`CC-BY-4.0`, `CC-BY-SA-4.0` by default; a pattern
  ending in `*` is a prefix match);
- NFC normalization with precomposed Bengali nukta letters, script/length
  checks, identical-pair drop;
- exact pair dedup and source dedup;
- 13-gram decontamination against FLORES+/IN22/bn-ja eval sets.

Writes a JSONL gold file and a summary report.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from anukom.data.decontaminate import Decontaminator  # noqa: E402

BN_RE = re.compile(r"[\u0980-\u09ff]")
DECOMPOSED_NUKTA_RE = re.compile("[\u09a1\u09a2\u09af]\u09bc")
WS_RE = re.compile(r"\s+")
DEFAULT_ALLOWED_FLAGS = ("bengali_digits_target", "ascii_quote_target")
DEFAULT_RELEASE_LICENSES = ("CC-BY-4.0", "CC-BY-SA-4.0")


def normalize(text: object) -> str:
    t = unicodedata.normalize("NFC", str(text or "")).strip()
    for old, new in (
        ("\u09a1\u09bc", "\u09dc"),
        ("\u09a2\u09bc", "\u09dd"),
        ("\u09af\u09bc", "\u09df"),
    ):
        t = t.replace(old, new)
    return WS_RE.sub(" ", t)


def bengali_ratio(text: str) -> float:
    stripped = "".join(text.split())
    if not stripped:
        return 0.0
    return len(BN_RE.findall(stripped)) / len(stripped)


def license_allowed(license_value: str, patterns: list[str]) -> bool:
    lic = str(license_value or "")
    for pat in patterns:
        if pat.endswith("*"):
            if lic.startswith(pat[:-1]):
                return True
        elif lic == pat:
            return True
    return False


def load_eval_texts() -> list[str]:
    texts: list[str] = []
    eval_dir = ROOT / "data" / "eval"
    for lang in ("en", "ja", "zh", "ko"):
        for name in (f"flores200_{lang}_dev.jsonl", f"flores200_{lang}_devtest.jsonl"):
            p = eval_dir / name
            if p.exists():
                for line in p.open(encoding="utf-8"):
                    if line.strip():
                        r = json.loads(line)
                        texts.append(str(r.get("source", "")))
                        texts.append(str(r.get("target", "")))
    for name in ("in22_gen.jsonl", "in22_conv.jsonl"):
        p = eval_dir / name
        if p.exists():
            for line in p.open(encoding="utf-8"):
                if line.strip():
                    r = json.loads(line)
                    texts.append(str(r.get("source", "")))
                    texts.append(str(r.get("target", "")))
    return texts


def digest(*parts: str) -> bytes:
    h = hashlib.blake2b(digest_size=16)
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\x1f")
    return h.digest()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--by-quality-dir",
        action="append",
        required=True,
        help="Directory containing {quality}/*.jsonl subdirectories",
    )
    ap.add_argument("--quality", action="append", default=None)
    ap.add_argument("--min-confidence", type=float, default=0.85)
    ap.add_argument("--allow-missing-confidence", action="store_true")
    ap.add_argument("--allow-flag", action="append", default=None)
    ap.add_argument(
        "--flag-field",
        choices=("auto", "quality_issues", "none"),
        default="auto",
        help=(
            "auto: use quality_auto_flags when present (CJK verified files), "
            "else quality_issues (en-bn Decisions files); "
            "quality_issues: always use quality_issues; none: no flag filter"
        ),
    )
    ap.add_argument("--track", choices=("research", "release"), default="research")
    ap.add_argument("--license-allow", action="append", default=None)
    ap.add_argument("--min-src-chars", type=int, default=8)
    ap.add_argument("--max-src-chars", type=int, default=800)
    ap.add_argument("--min-tgt-chars", type=int, default=8)
    ap.add_argument("--max-tgt-chars", type=int, default=1200)
    ap.add_argument("--min-bn-ratio", type=float, default=0.35)
    ap.add_argument("--no-dedup", action="store_true")
    ap.add_argument("--no-decontam", action="store_true")
    ap.add_argument("--out", type=Path, default=ROOT / "data/gold/gold_v1.jsonl")
    ap.add_argument(
        "--also-release-out",
        type=Path,
        default=None,
        help="Additionally write rows passing the release license allowlist here",
    )
    ap.add_argument(
        "--summary", type=Path, default=ROOT / "reports/gold_v1_summary.json"
    )
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    qualities = args.quality or ["very_good"]
    allowed_flags = set(
        DEFAULT_ALLOWED_FLAGS if args.allow_flag is None else args.allow_flag
    )
    release_patterns = args.license_allow or list(DEFAULT_RELEASE_LICENSES)

    files: list[Path] = []
    for base in map(Path, args.by_quality_dir):
        for q in qualities:
            files.extend(sorted((base / q).glob("*.jsonl")))
    if not files:
        raise SystemExit("no input files found")

    decon = None
    if not args.no_decontam:
        eval_texts = load_eval_texts()
        if eval_texts:
            decon = Decontaminator(eval_texts, n=13)
            print(f"decontamination: {len(eval_texts):,} eval texts", flush=True)
        else:
            print("decontamination: no eval files found, skipped", flush=True)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.summary.parent.mkdir(parents=True, exist_ok=True)

    dropped = collections.Counter()
    kept_by_lang = collections.Counter()
    kept_by_license = collections.Counter()
    kept_by_quality = collections.Counter()
    release_eligible = 0
    seen_pairs: set[bytes] = set()
    seen_sources: set[bytes] = set()
    n_read = n_kept = 0

    with args.out.open("w", encoding="utf-8", buffering=1024 * 1024) as fout:
        release_handle = None
        if args.also_release_out:
            args.also_release_out.parent.mkdir(parents=True, exist_ok=True)
            release_handle = args.also_release_out.open(
                "w", encoding="utf-8", buffering=1024 * 1024
            )
        for path in files:
            print(f"reading {path}", flush=True)
            with path.open(encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    if args.limit and n_read >= args.limit:
                        break
                    n_read += 1
                    row = json.loads(line)

                    quality = row.get("quality")
                    if quality not in qualities:
                        dropped["quality"] += 1
                        continue
                    conf = row.get("quality_confidence")
                    if conf is None:
                        if not args.allow_missing_confidence:
                            dropped["missing_confidence"] += 1
                            continue
                    elif float(conf) < args.min_confidence:
                        dropped["low_confidence"] += 1
                        continue

                    flags: list[str] = []
                    if args.flag_field == "quality_issues":
                        flags = list(row.get("quality_issues") or [])
                    elif args.flag_field == "auto":
                        auto_flags = row.get("quality_auto_flags")
                        flags = list(
                            auto_flags
                            if auto_flags is not None
                            else (row.get("quality_issues") or [])
                        )
                    bad_flags = [x for x in flags if x not in allowed_flags]
                    if bad_flags:
                        dropped["flag:" + ",".join(sorted(bad_flags))] += 1
                        continue

                    lic = str(row.get("license") or "")
                    lic_ok = license_allowed(lic, release_patterns)
                    if args.track == "release" and not lic_ok:
                        dropped["license"] += 1
                        continue

                    src = normalize(row.get("source"))
                    tgt = normalize(row.get("target"))
                    if DECOMPOSED_NUKTA_RE.search(tgt) or DECOMPOSED_NUKTA_RE.search(src):
                        dropped["decomposed_nukta"] += 1
                        continue
                    if not src or not tgt or src == tgt:
                        dropped["empty_or_identical"] += 1
                        continue
                    if (
                        len(src) < args.min_src_chars
                        or len(tgt) < args.min_tgt_chars
                        or len(src) > args.max_src_chars
                        or len(tgt) > args.max_tgt_chars
                    ):
                        dropped["length"] += 1
                        continue
                    if bengali_ratio(tgt) < args.min_bn_ratio:
                        dropped["low_bengali"] += 1
                        continue

                    if decon is not None and (
                        decon.is_contaminated(src) or decon.is_contaminated(tgt)
                    ):
                        dropped["decontam"] += 1
                        continue

                    if not args.no_dedup:
                        pair_key = digest(src, tgt)
                        src_key = digest(src)
                        if pair_key in seen_pairs or src_key in seen_sources:
                            dropped["duplicate"] += 1
                            continue
                        seen_pairs.add(pair_key)
                        seen_sources.add(src_key)

                    out = dict(row)
                    out["source"] = src
                    out["target"] = tgt
                    out["gold_version"] = "v1"
                    out["gold_track"] = args.track
                    fout.write(json.dumps(out, ensure_ascii=False) + "\n")
                    n_kept += 1
                    lang = str(row.get("src_lang") or "?")
                    kept_by_lang[lang] += 1
                    kept_by_license[lic or "?"] += 1
                    kept_by_quality[quality] += 1
                    if lic_ok:
                        release_eligible += 1
                        if release_handle is not None:
                            rel = dict(out)
                            rel["gold_track"] = "release"
                            release_handle.write(json.dumps(rel, ensure_ascii=False) + "\n")
                    if n_kept % 100000 == 0:
                        print(f"  kept {n_kept:,} / read {n_read:,}", flush=True)
        if release_handle is not None:
            release_handle.close()

    summary = {
        "out": str(args.out),
        "track": args.track,
        "qualities": qualities,
        "min_confidence": args.min_confidence,
        "allow_missing_confidence": args.allow_missing_confidence,
        "allowed_flags": sorted(allowed_flags),
        "flag_field": args.flag_field,
        "release_license_patterns": release_patterns,
        "decontaminated": decon is not None,
        "dedup": not args.no_dedup,
        "input_files": [str(p) for p in files],
        "rows_read": n_read,
        "rows_kept": n_kept,
        "release_license_eligible": release_eligible,
        "kept_by_quality": dict(kept_by_quality),
        "kept_by_lang": dict(kept_by_lang),
        "kept_by_license": dict(kept_by_license),
        "dropped": dict(dropped),
    }
    args.summary.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2)[:4000])


if __name__ == "__main__":
    main()
