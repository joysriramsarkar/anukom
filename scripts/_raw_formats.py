import collections
import zipfile
from pathlib import Path

def fmt(n):
    for u in ("B", "K", "M", "G"):
        if n < 1024 or u == "G":
            return f"{n:.0f}{u}" if u != "B" else f"{n}B"
        n /= 1024

for base in ["data/raw", "data/interim", "data/processed", "data/eval"]:
    print(f"\n===== {base} by extension =====")
    agg = collections.defaultdict(lambda: [0, 0])
    examples = {}
    for p in Path(base).rglob("*"):
        if not p.is_file() or ".cache" in p.parts:
            continue
        name = p.name.lower()
        ext = ".txt.zip" if name.endswith(".txt.zip") else p.suffix.lower()
        agg[ext][0] += 1
        agg[ext][1] += p.stat().st_size
        examples.setdefault(ext, str(p))
    for ext, (cnt, size) in sorted(agg.items(), key=lambda kv: -kv[1][1]):
        print(f"  {ext or '(none)'}: files={cnt} size={fmt(size)} e.g. {examples[ext]}")

print("\n===== raw groups detail =====")
for group in ["data/raw/opus", "data/raw/opus_cjk", "data/raw/samanantar", "data/raw/mono"]:
    print(f"\n-- {group} --")
    for p in sorted(Path(group).rglob("*")):
        if p.is_file():
            print(f"  {fmt(p.stat().st_size):>7}  {p}")

print("\n===== sample zip contents =====")
shown = 0
for p in sorted(Path("data/raw").rglob("*.zip")):
    try:
        with zipfile.ZipFile(p) as z:
            names = z.namelist()
        print(f"{p} ({fmt(p.stat().st_size)}): {names[:6]}")
        shown += 1
        if shown >= 6:
            break
    except Exception as e:
        print(p, "ERR", e)
