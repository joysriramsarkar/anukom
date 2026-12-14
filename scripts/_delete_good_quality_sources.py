from pathlib import Path

BASE = Path("data/good quality")
KEEP = "bn_ja_all_by_category.json"

deleted, kept = [], []
for p in sorted(BASE.iterdir()):
    if p.name == KEEP:
        kept.append(p.name)
    else:
        p.unlink()
        deleted.append(p.name)
print("deleted:")
for n in deleted:
    print(" -", n)
print("kept:", kept)
print("remaining:", [p.name for p in sorted(BASE.iterdir())])
