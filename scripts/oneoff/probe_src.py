import json, os

TMP = r"C:\Users\joysr\AppData\Local\Temp\opencode"
MAIN = r"\\wsl.localhost\Debian\home\joy\projects\onucom\data\good quality\bn_ja_all_by_category.json"

def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)

srcs = {
    "jp-bn.json": load(os.path.join(TMP, "jp-bn.json")),
    "bn_ja_pairs_300_399.json": load(os.path.join(TMP, "bn_ja_pairs_300_399.json")),
    "bn_ja_pairs_500_700.json": load(os.path.join(TMP, "bn_ja_pairs_500_700.json")),
    "bn_ja_pairs_701_1000.json": load(os.path.join(TMP, "bn_ja_pairs_701_1000.json")),
    "Qwen1.json": load(os.path.join(TMP, "Qwen_json_20261214_qqpcpdhfj.json")),
    "Qwen2.json": load(os.path.join(TMP, "Qwen_json_20261214_r7rj4lptz.json")),
}

for name, data in srcs.items():
    print("=" * 20, name, "type:", type(data).__name__)
    if isinstance(data, dict):
        print("  keys:", list(data.keys())[:10])
        for k in list(data.keys())[:2]:
            v = data[k]
            print("   ", k, "=>", type(v).__name__, (list(v.keys())[:8] if isinstance(v, dict) else (len(v) if isinstance(v, list) else v)))
    else:
        print("  len:", len(data))
        for it in data[:2]:
            print("  item keys:", list(it.keys()))
            print("  item:", json.dumps(it, ensure_ascii=False)[:300])

main = load(MAIN)
cats = main["categories"]
recs = []
for c in cats:
    for r in c:
        recs.append(r)
print("total recs:", len(recs))
# show one full record
print(json.dumps(recs[0], ensure_ascii=False, indent=1)[:800])
# check record fields
r = recs[0]
print("record fields:", list(r.keys()))
for f in r:
    if f not in ("bn", "ja"):
        print("  ", f, "=", json.dumps(r[f], ensure_ascii=False)[:120])
