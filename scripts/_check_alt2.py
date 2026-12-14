from datetime import datetime
from pathlib import Path

hits = []
for p in Path("data").rglob("*"):
    if p.is_file() and "alt" in p.name.lower():
        hits.append(p)
for p in sorted(hits, key=lambda x: -x.stat().st_mtime):
    mt = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    print(f"{mt}  {p.stat().st_size:>12,}  {p}")
