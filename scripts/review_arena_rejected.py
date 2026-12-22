#!/usr/bin/env python3
"""Pair-match Arena verdicts and produce auditable accepted/rejected outputs."""
from __future__ import annotations

import collections
import json
import unicodedata
from pathlib import Path

BASE = Path("data/unified/curated/ja-bn/incoming/arena_claude")
INCOMING = BASE / "arena_claude_bn_ja.jsonl"
PARTIAL = BASE / "verdicts/verdicts.jsonl"
MERGED = Path("data/good quality/unverified/bn_ja_all_unique_merged.json")
FULL_VERDICTS = Path("data/good quality/unverified/verdicts_merged/verdicts.jsonl")
OUT = BASE / "reviewed"

def read_jsonl(path: Path):
    return [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]

def key(ja, bn):
    return (unicodedata.normalize("NFC", str(ja)).strip(), unicodedata.normalize("NFC", str(bn)).strip())

incoming = read_jsonl(INCOMING)
pool = json.loads(MERGED.read_text(encoding="utf-8"))
partial = read_jsonl(PARTIAL)
full_verdicts = read_jsonl(FULL_VERDICTS)

pool_by_id = {str(r["id"]): r for r in pool}
if len(pool_by_id) != len(pool):
    raise SystemExit("duplicate IDs in merged source; refusing to write")
incoming_by_id = {str(r["id"]): r for r in incoming}
if len(incoming_by_id) != len(incoming):
    raise SystemExit("duplicate IDs in Arena input; refusing to write")
verdict_by_pair = {}
conflicts = []
for v in partial:
    r = incoming_by_id.get(str(v["id"]))
    if r is None:
        continue
    k = key(r["source"], r["target"])
    verdict_by_pair[k] = v
for v in full_verdicts:
    r = pool_by_id.get(str(v["id"]))
    if r is None:
        continue
    k = key(r["ja"], r["bn"])
    old = verdict_by_pair.get(k)
    if old and old.get("quality") != v.get("quality"):
        conflicts.append({"pair": k, "partial": old.get("quality"), "merged": v.get("quality")})
    else:
        verdict_by_pair[k] = v
if conflicts:
    raise SystemExit(f"conflicting pair verdicts: {len(conflicts)}; refusing to write")

full, accepted, rejected, unverified = [], [], [], []
counts = collections.Counter()
by_batch = collections.defaultdict(collections.Counter)
pair_seen = set()
duplicate_rows = []
for row in incoming:
    k = key(row["source"], row["target"])
    v = verdict_by_pair.get(k)
    r = dict(row)
    for field in ("source", "target"):
        r[field] = unicodedata.normalize("NFC", str(r[field])).strip()
        for bad, good in (("\u09af\u09bc", "\u09df"), ("\u09a1\u09bc", "\u09dc"), ("\u09a2\u09bc", "\u09dd")):
            r[field] = r[field].replace(bad, good)
            if bad in r[field]:
                raise SystemExit(f"decomposed Bengali nukta remains in row {r['id']}")
    if v:
        r.update(quality=v["quality"], quality_reason=v.get("reason"),
                 quality_issues=v.get("issues", []), quality_confidence=v.get("confidence"),
                 quality_probs=v.get("probs"), verified=v["quality"] != "rejected")
        q = v["quality"]
    else:
        r.update(quality="unverified", verified=False)
        q = "unverified"
    # Clean only exact duplicates from the usable set; preserve all originals in full/archive.
    duplicate = q in ("very_good", "medium") and k in pair_seen
    full.append(r)
    if duplicate:
        duplicate_rows.append({"id": r["id"], "pair": list(k), "batch": r.get("batch")})
        continue
    if q in ("very_good", "medium"):
        pair_seen.add(k)
        accepted.append(r)
    elif q == "rejected":
        rejected.append(r)
    else:
        unverified.append(r)
    counts[q] += 1
    by_batch[str(r.get("batch", "unknown"))][q] += 1

if len(incoming) != 100061 or len(rejected) < 30000 or len(unverified) > 10:
    raise SystemExit(f"unexpected coverage/counts: input={len(incoming)} counts={dict(counts)}")
OUT.mkdir(parents=True, exist_ok=True)
def write_rows(name, rows):
    p = OUT / name
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return str(p)

paths = {
    "all": write_rows("arena_all_rows_with_verdicts.jsonl", full),
    "accepted": write_rows("arena_accepted_very_good_medium.jsonl", accepted),
    "rejected_archive": write_rows("arena_rejected_archive.jsonl", rejected),
    "unverified": write_rows("arena_unverified.jsonl", unverified),
    "exact_duplicates_removed_from_accepted": write_rows("arena_accepted_exact_duplicates.jsonl", duplicate_rows),
}
summary = {"input_rows": len(incoming), "verdicts_by_quality": dict(counts),
           "accepted_rows_after_exact_dedup": len(accepted), "rejected_archived": len(rejected),
           "unverified": len(unverified), "exact_duplicates_removed_from_accepted": len(duplicate_rows),
           "pair_verdict_conflicts": len(conflicts), "outputs": paths,
           "by_batch": {k: dict(v) for k, v in sorted(by_batch.items())}}
(OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False, indent=2))
