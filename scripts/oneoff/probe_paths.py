import sys, json, os

paths = [
    r"C:\Users\joysr\AppData\Local\Temp\opencode",
    r"\\wsl.localhost\Debian\home\joy\projects\onucom",
]
for p in paths:
    print("PATH:", repr(p))
    try:
        for fn in sorted(os.listdir(p)):
            print("   ", fn)
    except Exception as e:
        print("   ERR", e)

main = r"\\wsl.localhost\Debian\home\joy\projects\onucom\data\good quality\bn_ja_all_by_category.json"
print("main exists:", os.path.exists(main))
try:
    d = json.load(open(main))
    print("main keys:", list(d.keys()))
    print("cats:", len(d.get("categories", [])))
    print("recs sample:", json.dumps(d["categories"][0] if isinstance(d["categories"], list) else d["categories"], ensure_ascii=False)[:500])
except Exception as e:
    print("main ERR", e)
