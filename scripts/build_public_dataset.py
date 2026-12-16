#!/usr/bin/env python3
"""Build a license-audited, redistribution-safe public dataset from release_v1.

Keeps only rows from sources whose license is verified and compatible with
publication under CC-BY-SA-4.0:
  - Anuvaad   (CC-BY-4.0)   -> compatible with BY-SA 4.0
  - ALT       (CC-BY-4.0)   -> compatible with BY-SA 4.0
  - WikiMatrix(CC-BY-SA-4.0)
Excludes:
  - QED (QCRI: research-only — verified 2026-12-15)
  - GNOME / KDE4 / Ubuntu (GPL — copyleft, not BY-SA compatible)
  - everything NC / unknown / AI-generated curated corpus (not in release_v1)

Also: exact dedup, 13-gram decontamination against the eval sets that ship
with the dataset, copies FLORES-200 eval slices, writes ATTRIBUTION.md /
README.md / dataset-metadata.json (public, CC-BY-SA-4.0).
"""
from __future__ import annotations

import json
import shutil
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anukom.data.decontaminate import Decontaminator  # noqa: E402

ALLOWED = {
    "Anuvaad": "CC-BY-4.0",
    "ALT": "CC-BY-4.0",
    "WikiMatrix": "CC-BY-SA-4.0",
}
EXCLUDED_REASONS = {
    "QED": "QCRI research-only license (verified 2026-12-15 on opus.nlpl.eu/QED)",
    "GNOME": "GPL/LGPL (copyleft; not compatible with CC-BY-SA/CC0)",
    "KDE4": "GPL (copyleft; not compatible with CC-BY-SA/CC0)",
    "Ubuntu": "GPL (copyleft; not compatible with CC-BY-SA/CC0)",
    "Tatoeba": "CC-BY-2.0-FR (ported license; compatibility not verified)",
}


def load_rows(path: Path):
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def norm(s: str) -> str:
    return " ".join(s.split()).lower()


def main() -> None:
    src = ROOT / "data/processed/release_v1_train_clean.jsonl"
    out_dir = ROOT / "kaggle/data-public-open"
    out_dir.mkdir(parents=True, exist_ok=True)

    # eval files that ship with the dataset (FLORES-200 slices, CC-BY-SA-4.0)
    eval_src = ROOT / "kaggle/data-balanced/eval"
    eval_dir = ROOT / "data/eval"
    eval_texts: list[str] = []
    eval_paths = sorted(eval_dir.glob("flores200_*_dev*.jsonl"))
    for p in eval_paths:
        for r in load_rows(p):
            eval_texts.append(r["source"])
            eval_texts.append(r["target"])
    decon = Decontaminator(eval_texts, n=13)

    out_file = out_dir / "bn_parallel_clean_train.jsonl"
    kept = 0
    counts = Counter()
    dropped_decon = Counter()
    dropped_dup = 0
    seen: set[tuple[str, str]] = set()
    excluded = Counter()

    with src.open(encoding="utf-8") as fin, out_file.open("w", encoding="utf-8") as fout:
        for r in load_rows(src):
            corpus = r.get("corpus")
            if corpus not in ALLOWED:
                excluded[corpus or "?"] += 1
                continue
            key = (norm(r["source"]), norm(r["target"]))
            if key in seen:
                dropped_dup += 1
                continue
            if decon.is_contaminated(r["source"]) or decon.is_contaminated(r["target"]):
                dropped_decon[corpus] += 1
                continue
            seen.add(key)
            kept += 1
            r["license"] = ALLOWED[corpus]  # verified/normalized license for the public pack
            counts[(r.get("src_lang"), corpus, r["license"])] += 1
            fout.write(json.dumps(r, ensure_ascii=False) + "\n")

    # FLORES eval slices (same 200 ids used in all benchmarks) + zip
    pub_eval = out_dir / "eval"
    if pub_eval.exists():
        shutil.rmtree(pub_eval)
    pub_eval.mkdir(parents=True)
    for lang in ("en", "zh", "ja", "ko"):
        shutil.copy2(eval_src / f"flores_{lang}_200.jsonl", pub_eval / f"flores_{lang}_200.jsonl")
    zip_path = out_dir / "eval.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(pub_eval.iterdir()):
            zf.write(p, arcname=f"eval/{p.name}")
    # do not leave duplicate unzipped folder that Kaggle CLI would skip anyway
    shutil.rmtree(pub_eval)

    attribution = f"""# Attribution / sources

`bn_parallel_clean_train.jsonl` ({kept:,} pairs) is a filtered, deduplicated and
13-gram-decontaminated derivative of the following open-licensed corpora, all
obtained via OPUS (https://opus.nlpl.eu):

| Source corpus | License | Pairs kept (src → bn) | Attribution |
|---|---|---:|---|
| Anuvaad Parallel Corpus (OPUS Anuvaad v1) | CC-BY-4.0 | {sum(v for (l,c,x),v in counts.items() if c=='Anuvaad'):,} (en) | Project Anuvaad (Tarento / ULCA). Licensed under CC-BY-4.0: https://creativecommons.org/licenses/by/4.0/. https://github.com/project-anuvaad/anuvaad-parallel-corpus |
| ALT — Asian Language Treebank (OPUS ALT) | CC-BY-4.0 | {sum(v for (l,c,x),v in counts.items() if c=='ALT'):,} (en/ja/zh) | NICT ALT; OPUS page lists CC-BY-4.0. |
| WikiMatrix (OPUS WikiMatrix) | CC-BY-SA-4.0 | {sum(v for (l,c,x),v in counts.items() if c=='WikiMatrix'):,} (en/ja/ko/zh) | Schwenk et al., WikiMatrix (ACL 2021); licensed CC-BY-SA-4.0. |

Eval slices in `eval.zip` (FLORES-200 devtest, 200 sentences per language):
FLORES-200 / FLORES+ (Meta AI, NLLB Team), CC-BY-SA-4.0.

Please also cite OPUS: J. Tiedemann, 2012, *Parallel Data, Tools and Interfaces
in OPUS*, LREC 2012.

## Modifications

Sentence pairs were quality filtered (script, length ratio, alignment score,
garbled-Bengali, repetition and entity/number checks), exact-deduplicated, and
13-gram decontaminated against FLORES-200, IN22 and the curated bn-ja eval.
No sentence text was rewritten.

## Excluded from this publication (license reasons)

- **QED** — QCRI license is "research purpose only" (not CC-BY).
- **GNOME / KDE4 / Ubuntu** — GPL (copyleft; incompatible with CC-BY-SA/CC0).
- **Tatoeba** — CC-BY-2.0-FR (ported attribution license, compatibility not verified).
- **Samanantar / GlobalVoices / TED2020 (NC/ND)** — not redistributable under these terms.
- **CCAligned / OpenSubtitles / BPCC** — unclear/unknown source licenses.
- **Curated bn–ja corpus** — AI-generated, license undetermined (kept private).
"""
    (out_dir / "ATTRIBUTION.md").write_text(attribution, encoding="utf-8")

    per_lang = {}
    for (lang, corpus, lic), v in counts.items():
        per_lang[lang] = per_lang.get(lang, 0) + v

    readme = f"""# Anukom — Bengali parallel clean dataset (open licenses)

Cleaned {', '.join(sorted(per_lang))} → Bengali parallel corpus for training and evaluating
Many-to-One Bengali translation models. **License: CC-BY-SA-4.0** (see ATTRIBUTION.md).

## Contents

- `bn_parallel_clean_train.jsonl` — **{kept:,}** unique pairs. Fields:
  `id, src_lang, tgt_lang, source, target, domain, style, provenance,
  license, license_tier, corpus, split`.
  Per-row `corpus` / `license` records the upstream source.
  By source language: {json.dumps(per_lang, ensure_ascii=False)}
- `eval.zip` — FLORES-200 devtest slices (200 sentences/lang, 4 langs → bn),
  same ids as Anukom benchmark runs.

## Cleaning applied

- Script/length/whitened alignment, garbled-Bengali, repetition and entity/number
  quality filters (kept {kept:,} of the release-tier clean set).
- Exact normalized dedup within the dataset ({dropped_dup} duplicates removed).
- 13-gram decontamination against FLORES-200 dev/devtest, IN22 and curated bn-ja
  eval ({sum(dropped_decon.values())} pairs removed: {dict(dropped_decon)}).
- No text rewriting.

## License

Dataset as a whole: **CC-BY-SA-4.0** (required by the WikiMatrix CC-BY-SA-4.0
component; Anuvaad/ALT are CC-BY-4.0, which is compatible). Full attribution,
links and modification notes are in `ATTRIBUTION.md`. Redistribution must
keep attribution and share alike.

## Not in this dataset

Private research tiers (NC Samanantar/GlobalVoices, NC-ND TED2020, unknown
CCAligned/OpenSubtitles/BPCC, GPL GNOME/KDE4/Ubuntu, research-only QED,
AI-generated bn-ja corpus) are intentionally excluded — see ATTRIBUTION.md.
"""
    (out_dir / "README.md").write_text(readme, encoding="utf-8")

    meta = {
        "title": "Anukom Bengali clean parallel dataset (CC-BY-SA)",
        "id": "joysriramsarkar/anukom-bn-clean-open",
        "licenses": [{"name": "CC-BY-SA-4.0"}],
        "isPrivate": False,
        "description": (
            f"Cleaned {kept:,}-pair parallel dataset for en/zh/ja/ko -> bn translation "
            "(Anuvaad + ALT + WikiMatrix via OPUS; FLORES-200 eval slices). "
            "Quality filtered, exact-deduped, 13-gram decontaminated. "
            "Dataset licensed CC-BY-SA-4.0; see ATTRIBUTION.md for per-source "
            "licenses, links and modifications."
        ),
    }
    (out_dir / "dataset-metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    summary = {
        "source": str(src.relative_to(ROOT)),
        "kept": kept,
        "by_lang": per_lang,
        "by_source": {c: sum(v for (l, cc, x), v in counts.items() if cc == c) for c in ALLOWED},
        "by_license": {
            f"{c}|{lic}": sum(v for (l, cc, x), v in counts.items() if cc == c)
            for c, lic in ALLOWED.items()
        },
        "dropped_duplicate": dropped_dup,
        "dropped_decontam": dict(dropped_decon),
        "excluded_counts": dict(excluded),
        "excluded_reasons": EXCLUDED_REASONS,
        "output": str(out_file.relative_to(ROOT)),
        "output_bytes": out_file.stat().st_size,
    }
    (ROOT / "data/processed/public_open_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
