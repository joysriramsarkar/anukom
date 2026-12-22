import os, glob

roots = ["\\\\wsl.localhost\\Debian\\home\\joy\\projects\\onucom"]
extra = os.path.expanduser("~")
targets = ["jp-bn.json", "bn_ja_pairs_", "Qwen_json_", "bn_ja_all_by_category.json"]

found = []

def scan(path):
    try:
        for name in os.listdir(path):
            p = os.path.join(path, name)
            if os.path.isdir(p) and not name.startswith("."):
                scan(p)
            else:
                for t in targets:
                    if t in name:
                        found.append(p)
    except Exception as e:
        pass

for r in roots:
    scan(r)
# also home dir
scan(extra)

for f in sorted(found):
    print(f)
print("total:", len(found))
