import hashlib
import zipfile
from datetime import datetime
from pathlib import Path

alt_dirs = sorted({p for p in Path("data/raw").rglob("*") if p.is_dir() and p.name == "ALT"})
print("ALT dirs:", alt_dirs)

for d in alt_dirs:
    print(f"\n===== {d} =====")
    for p in sorted(d.iterdir()):
        if p.is_file():
            mt = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            print(f"  {p.stat().st_size:>12,}  {mt}  {p.name}")
    for doc in ("README", "LICENSE", "MANIFEST.json"):
        f = d / doc
        if f.exists():
            print(f"--- {doc} ---")
            print(f.read_text(encoding="utf-8", errors="replace")[:1200])
    for z in sorted(d.glob("*.zip")):
        print(f"--- zip: {z.name} ---")
        with zipfile.ZipFile(z) as zf:
            for info in zf.infolist():
                data = zf.read(info.filename)
                h_zip = hashlib.sha256(data).hexdigest()[:16]
                disk = d / info.filename
                if disk.exists():
                    raw = disk.read_bytes()
                    h_disk = hashlib.sha256(raw).hexdigest()[:16]
                    same = h_zip == h_disk
                    crlf_disk = raw.count(b"\r\n"); crlf_zip = data.count(b"\r\n")
                    bom = raw[:3] == b"\xef\xbb\xbf"
                    print(f"  {info.filename}: zip={len(data)}B disk={len(raw)}B same={same} zip_lines={data.count(bytes([10]))} disk_lines={raw.count(bytes([10]))} crlf_zip={crlf_zip} crlf_disk={crlf_disk} bom_disk={bom}")
                    if not same:
                        # first differing line
                        zl = data.splitlines(); dl = raw.splitlines()
                        for i, (a, b) in enumerate(zip(zl, dl)):
                            if a != b:
                                print(f"    first diff line {i+1}:\n      ZIP : {a[:140]!r}\n      DISK: {b[:140]!r}")
                                break
                        if len(zl) != len(dl):
                            print(f"    line counts differ: zip={len(zl)} disk={len(dl)}")
                else:
                    print(f"  {info.filename}: zip={len(data)}B (no extracted file)")
