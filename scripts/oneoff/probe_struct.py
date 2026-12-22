import json, os

MAIN = r"\\wsl.localhost\Debian\home\joy\projects\onucom\data\good quality\bn_ja_all_by_category.json"

def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)

main = load(MAIN)
cats = main["categories"]
out = []
out.append("categories type: " + type(cats).__name__)
if isinstance(cats, dict):
    out.append("cats keys: " + json.dumps(list(cats.keys()), ensure_ascii=False))
    for k, v in list(cats.items())[:3]:
        out.append(f"cat {k!r} -> {type(v).__name__} len={len(v) if hasattr(v,'__len__') else '?'}")
        if isinstance(v, list) and v:
            out.append("  first elem type: " + type(v[0]).__name__)
            out.append("  first elem: " + json.dumps(v[0], ensure_ascii=False)[:300])
elif isinstance(cats, list):
    for i, c in enumerate(cats[:3]):
        out.append(f"cat[{i}] type: {type(c).__name__}")
        if isinstance(c, dict):
            out.append("  keys: " + json.dumps(list(c.keys()), ensure_ascii=False))
            for k, v in list(c.items())[:1]:
                out.append(f"  {k} type {type(v).__name__}")
                if isinstance(v, list) and v:
                    out.append("  v[0]: " + json.dumps(v[0], ensure_ascii=False)[:300])

out.append("total: " + str(main.get("total")))
out.append("unique_bn: " + str(main.get("unique_bn")))
out.append("unique_ja: " + str(main.get("unique_ja")))
srcs = main.get("sources", [])
out.append("sources type: " + type(srcs).__name__ + " len=" + str(len(srcs)))
if srcs:
    out.append("sources[0]: " + json.dumps(srcs[0], ensure_ascii=False)[:300])
out.append("exact_category_map: " + json.dumps(main.get("exact_category_map"), ensure_ascii=False)[:400])
out.append("prefix_category_map: " + json.dumps(main.get("prefix_category_map"), ensure_ascii=False)[:400])
out.append("fallback_topic_labels: " + json.dumps(main.get("fallback_topic_labels"), ensure_ascii=False)[:400])

with open("probe_struct_out.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(out))
