#!/usr/bin/env python3
"""Aggregate ko->bn subagent verdicts and merge with the rejected source rows."""
import json, pathlib, collections
SRC = pathlib.Path("data/good quality/anukom_ko_bn_100001_110000_rejected.json")
VDIR = pathlib.Path("/mnt/c/Users/joysr/AppData/Local/Temp/opencode/ko_bn_verdicts")
OUT = pathlib.Path("data/good quality/anukom_ko_bn_100001_110000_rejected_judged.jsonl")
SUMMARY = pathlib.Path("reports/ko_bn_rejected_judged_summary.json")

src = json.load(open(SRC, encoding="utf-8"))
by_id = {r["id"]: r for r in src}
assert len(by_id) == len(src)

verdicts = {}
for p in sorted(VDIR.glob("batch_*.json")):
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        print("BAD FILE", p, e); continue
    if not isinstance(data, list):
        print("NOT LIST", p); continue
    for v in data:
        verdicts[v["id"]] = v
print("verdicts collected:", len(verdicts), "of", len(src))

missing = [rid for rid in by_id if rid not in verdicts]
print("missing:", len(missing))
if missing:
    print(missing[:20])

counts = collections.Counter(v.get("verdict") for v in verdicts.values())
print("counts:", dict(counts))

OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("w", encoding="utf-8", newline="\n") as f:
    for rid, r in by_id.items():
        v = verdicts.get(rid, {"verdict": "unjudged", "reason": "no verdict"})
        rec = dict(r)
        rec["semantic_verdict"] = v.get("verdict")
        rec["semantic_reason"] = v.get("reason")
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

summary = {
    "source_rows": len(src),
    "judged_rows": len(verdicts),
    "missing": len(missing),
    "verdict_counts": dict(counts),
    "missing_ids": missing,
}
SUMMARY.parent.mkdir(parents=True, exist_ok=True)
SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("written", OUT, "and", SUMMARY)