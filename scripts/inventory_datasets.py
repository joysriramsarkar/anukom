"""Inventory every dataset currently on disk (and its lineage/status).

Walks data/ and kaggle/data/, records size + fast line counts for text
files, aggregates by directory, checks git tracked/ignored status, and
writes reports/dataset_inventory.md for manual verification.
"""

import collections
import json
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(".")
TEXT_EXT = {".jsonl", ".json", ".txt", ".tsv", ".csv", ".md", ".yaml", ".yml", ".xml", ".gz"}
SKIP_PARTS = {".cache"}


def fast_lines(p: Path) -> int:
    n = 0
    with p.open("rb") as f:
        while True:
            chunk = f.read(8 * 1024 * 1024)
            if not chunk:
                break
            n += chunk.count(b"\n")
    return n


def fmt_size(n):
    for unit in ("B", "K", "M", "G"):
        if n < 1024 or unit == "G":
            return f"{n:.1f}{unit}" if unit != "B" else f"{n}B"
        n /= 1024


tracked = set(subprocess.run(["git", "ls-files"], capture_output=True, text=True).stdout.splitlines())

files = []
for base in [Path("data"), Path("kaggle/data")]:
    for p in sorted(base.rglob("*")):
        if not p.is_file() or SKIP_PARTS & set(p.parts):
            continue
        size = p.stat().st_size
        lines = fast_lines(p) if p.suffix.lower() in TEXT_EXT and not p.name.endswith(".zip") else None
        files.append({
            "path": str(p), "size": size, "lines": lines,
            "mtime": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d"),
            "tracked": str(p) in tracked,
        })
print(f"files inventoried: {len(files)}")

# special: good-quality merged records count
gq = Path("data/good quality/bn_ja_all_by_category.json")
gq_records = None
if gq.exists():
    d = json.loads(gq.read_text(encoding="utf-8"))
    gq_records = d["total"]

def agg(prefix):
    sel = [f for f in files if f["path"].startswith(prefix)]
    return sum(f["size"] for f in sel), sum(f["lines"] or 0 for f in sel), len(sel)

lines_out = []
lines_out.append("# Dataset Inventory — বর্তমান অবস্থান ও যাচাই মানচিত্র")
lines_out.append("")
lines_out.append(f"তৈরি: এই স্ক্রিপ্ট (`scripts/inventory_datasets.py`) চালিয়ে। "
                 f"মোট ফাইল: {len(files)}। লাইন গণনা = newline সংখ্যা (binary দ্রুত গণনা)।")
lines_out.append("")
lines_out.append("## ১. ডিরেক্টরি সারসংক্ষেপ")
lines_out.append("")
lines_out.append("| অবস্থান | আকার | ফাইল | মোট লাইন | Git স্ট্যাটাস |")
lines_out.append("|---|---:|---:|---:|---|")
dirs = [
    ("data/raw", "ignored (.gitignore: data/raw/)"),
    ("data/interim", "ignored (data/interim/)"),
    ("data/processed", "ignored (data/processed/)"),
    ("data/eval", "ignored (data/eval/)"),
    ("data/good quality", "**untracked — লোকাল একমাত্র কপি**"),
    ("data/gold", "ignored; খালি"),
    ("data/synthetic", "ignored; খালি"),
    ("data/cards", "8K — দেখুন নিচে"),
    ("data/manifests", "tracked (exception !data/manifests/*.md|yaml)"),
    ("kaggle/data", "local snapshot (Kaggle dataset-এর কপি)"),
]
for prefix, status in dirs:
    s, l, n = agg(prefix)
    lines_out.append(f"| `{prefix}` | {fmt_size(s)} | {n} | {l:,} | {status} |")
s, l, n = agg("data")
lines_out.append(f"| **data/ মোট** | **{fmt_size(s)}** | **{n}** | **{l:,}** | |")

lines_out.append("")
lines_out.append("## ২. মূল ফাইলসমূহ (যাচাইয়ের জন্য)")
lines_out.append("")
lines_out.append("| ফাইল | আকার | সারি/লাইন | তারিখ | tracked? |")
lines_out.append("|---|---:|---:|---|---|")
KEY = [
    "data/good quality/bn_ja_all_by_category.json",
    "data/processed/research_v1_train.jsonl", "data/processed/research_v1_dev.jsonl",
    "data/processed/release_v1_train.jsonl", "data/processed/release_v1_dev.jsonl",
    "data/processed/train_v1_balanced.jsonl", "data/processed/dev_v1_small.jsonl",
    "data/processed/train_100k_cjk_filtered.jsonl", "data/processed/train_100k_clean.jsonl",
    "data/interim/samanantar_bn.jsonl", "data/interim/mono/bnwiki.jsonl",
    "kaggle/data/train_100k.jsonl",
    "data/interim/_tiny100_train.jsonl", "data/interim/_tiny20_heldout.jsonl",
    "data/interim/_smoke.jsonl",
]
by_path = {f["path"]: f for f in files}
for k in KEY:
    f = by_path.get(k)
    if f:
        extra = f" (records={gq_records})" if k.endswith("bn_ja_all_by_category.json") else ""
        lines_out.append(f"| `{k}` | {fmt_size(f['size'])} | {(f['lines'] or 0):,}{extra} | {f['mtime']} | {f['tracked']} |")
    else:
        lines_out.append(f"| `{k}` | — | **নেই** | | |")

lines_out.append("")
lines_out.append("## ৩. Interim পরিষ্কার ডেটা (data/interim/opus_cjk/*.jsonl)")
lines_out.append("")
lines_out.append("| ফাইল | আকার | লাইন |")
lines_out.append("|---|---:|---:|")
for f in sorted([x for x in files if x["path"].startswith("data/interim/opus_cjk/") and x["path"].endswith(".jsonl")], key=lambda x: x["path"]):
    lines_out.append(f"| `{f['path']}` | {fmt_size(f['size'])} | {(f['lines'] or 0):,} |")

lines_out.append("")
lines_out.append("## ৪. Raw ডেটা (data/raw) — corpus-দল অনুযায়ী মোট")
lines_out.append("")
lines_out.append("| গ্রুপ | আকার | ফাইল |")
lines_out.append("|---|---:|---:|")
groups = collections.defaultdict(list)
for f in files:
    if f["path"].startswith("data/raw/"):
        parts = Path(f["path"]).parts
        key = "/".join(parts[:3]) if len(parts) > 3 else "/".join(parts[:2])
        groups[key].append(f)
for key in sorted(groups):
    sel = groups[key]
    lines_out.append(f"| `{key}` | {fmt_size(sum(x['size'] for x in sel))} | {len(sel)} |")

lines_out.append("")
lines_out.append("## ৫. Eval ডেটা")
lines_out.append("")
lines_out.append("| অবস্থান | আকার | ফাইল | লাইন |")
lines_out.append("|---|---:|---:|---:|")
for prefix in ["data/eval/flores/devtest", "data/eval/flores/dev", "data/eval/flores200"]:
    s, l, n = agg(prefix)
    if n:
        lines_out.append(f"| `{prefix}` | {fmt_size(s)} | {n} | {l:,} |")
for f in sorted([x for x in files if x["path"].startswith("data/eval/") and x["path"].endswith(".jsonl") and "flores/" not in x["path"]], key=lambda x: x["path"]):
    lines_out.append(f"| `{f['path']}` | {fmt_size(f['size'])} | {(f['lines'] or 0):,} |")

lines_out.append("")
lines_out.append("## ৬. বংশলতিকা (lineage)")
lines_out.append("")
lines_out.append("```")
lines_out.append("data/raw/ (OPUS, BPCC sample, Samanantar, Wikipedia, FLORES, IN22, ALT)")
lines_out.append("  -> data/interim/ (পরিষ্কার: en-bn 6,402,547 · CJK interim shards · Samanantar 1.5M · bnwiki mono)")
lines_out.append("     -> data/processed/ mixes: research_v1 (6,564,346/133,024) · release_v1 (1,088,301/21,822)")
lines_out.append("        · train_v1_balanced (891,893)")
lines_out.append("     -> kaggle/data/train_100k.jsonl (99,943: en60k zh15k ja14943 ko10k)  [Kaggle dataset anukom-data-v1]")
lines_out.append("     -> data/processed/train_100k_clean.jsonl NEW (74,434: en60k + filtered CJK 14,434)")
lines_out.append("data/good quality/bn_ja_all_by_category.json (1,182 verified pairs, আজকের মার্জ)")
lines_out.append("  -> data/interim/_tiny100_train.jsonl + _tiny20_heldout.jsonl (Gate-1, বাক্য-ভাগ)")
lines_out.append("data/eval/ FLORES dev/devtest (1400+ নমুনা/ভাষায় উপলব্ধ সেট) — মূল্যায়ন, ট্রেনিং নয়")
lines_out.append("```")
lines_out.append("")
lines_out.append("## ৭. Cloud / Git অবস্থান")
lines_out.append("")
lines_out.append("- **GitHub:** শুধু কোড, রিপোর্ট, manifests (tracked)। ডেটা ফাইল commit হয় না (.gitignore: data/processed|raw|interim|eval|gold|synthetic)। `data/good quality/` untracked local-only।")
lines_out.append("- **Kaggle cloud datasets:** `anukom-data-v1` (train_100k স্ন্যাপশট + dev/eval), `anukom-ckpt-2000` (mT5 checkpoint-2000, resume-এর জন্য)।")
lines_out.append("- **Kaggle outputs (local copies):** `kaggle/output*` — adapters/checkpoints/predictions (ডেটা নয়, মডেল আর্টিফ্যাক্ট)।")
lines_out.append("- **HF cache (~/.cache/huggingface):** nllb-600M, comet-da, xlm-roberta-large (মডেল, ডেটা নয়)। LaBSE ডাউনলোড হয়নি (401)।")
lines_out.append("")
lines_out.append("## ৮. নিজে যাচাই করার কমান্ড")
lines_out.append("")
lines_out.append("```bash")
lines_out.append("wc -l data/processed/research_v1_train.jsonl data/processed/train_100k_clean.jsonl kaggle/data/train_100k.jsonl")
lines_out.append("head -1 data/processed/train_100k_clean.jsonl")
lines_out.append("python3 -c \"import json; d=json.load(open('data/good quality/bn_ja_all_by_category.json')); print(d['total'], sum(len(v) for v in d['categories'].values()))\"")
lines_out.append("du -sh data/*   # ডিরেক্টরি আকার")
lines_out.append("git status --short   # tracked/untracked অবস্থা")
lines_out.append("```")

Path("reports/dataset_inventory.md").write_text("\n".join(lines_out) + "\n", encoding="utf-8")
print("wrote reports/dataset_inventory.md")
for prefix, _ in dirs:
    s, l, n = agg(prefix)
    print(f"{prefix}: {fmt_size(s)} files={n} lines={l:,}")
