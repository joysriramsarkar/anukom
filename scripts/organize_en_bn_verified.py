#!/usr/bin/env python3
"""Organize en->bn Decisions verification output into unified verified/by_quality files."""
import json, pathlib, os
ROOT = pathlib.Path("/home/joy/projects/onucom")
PROD = ROOT/"data/unified/verification_large/en-bn/decisions/prod"
OUTBASE = ROOT/"data/unified/verified/en-bn/by_quality"
INPUTS = {
    "en_bn_labse_high": ROOT/"data/unified/filtered/en-bn/en_bn_labse_high.jsonl",
    "en_bn_labse_borderline": ROOT/"data/unified/filtered/en-bn/en_bn_labse_borderline.jsonl",
}
CHUNK_SIZE = 500

def chunk_path(out_dir, input_key, idx):
    shard = f"shard_{idx // 1000:03d}"
    return out_dir / input_key / shard / f"{input_key}_{idx:05d}.jsonl"

# open output files
for q in ("very_good","medium","rejected"):
    (OUTBASE/q).mkdir(parents=True, exist_ok=True)
handles = {q: open(OUTBASE/q/"en_bn.jsonl", "w", encoding="utf-8", buffering=1024*1024) for q in ("very_good","medium","rejected")}

counts = {q:0 for q in ("very_good","medium","rejected")}
total=0
for input_key, input_path in INPUTS.items():
    print("processing", input_key, flush=True)
    # cache chunk files
    chunk_cache = {}
    def get_chunk(idx):
        if idx not in chunk_cache:
            p = chunk_path(PROD, input_key, idx)
            recs = [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]
            chunk_cache[idx] = recs
        return chunk_cache[idx]
    with input_path.open(encoding="utf-8") as f:
        line_idx = -1
        for line in f:
            if not line.strip(): continue
            line_idx += 1
            row = json.loads(line)
            cidx = line_idx // CHUNK_SIZE
            pos = line_idx % CHUNK_SIZE
            recs = get_chunk(cidx)
            rec = recs[pos]
            quality = rec.get("quality")
            if quality not in ("very_good","medium","rejected"):
                # normalize
                if quality == "rejected": pass
                else:
                    # default unknown -> rejected? keep as-is mapped
                    quality = "rejected" if quality is None else quality
            # build unified record
            out = dict(row)  # source, target, id, domain, style, provenance, license, license_tier, corpus, split, src_lang, tgt_lang, labse_score
            out["quality"] = quality
            out["quality_reason"] = rec.get("reason")
            out["quality_issues"] = rec.get("flags") if rec.get("flags") else (rec.get("quality_issues") if rec.get("quality_issues") else [])
            out["quality_confidence"] = rec.get("confidence")
            out["quality_probs"] = rec.get("probabilities")
            out["quality_label"] = rec.get("label")
            out["method"] = rec.get("method")
            out["verified"] = (quality != "rejected")
            # normalize nukta in source/target
            import unicodedata
            for fld in ("source","target"):
                s = unicodedata.normalize("NFC", str(out.get(fld,"")))
                for bad,good in (("\u09af\u09bc","\u09df"),("\u09a1\u09bc","\u09dc"),("\u09a2\u09bc","\u09dd")):
                    s = s.replace(bad,good)
                out[fld]=s
            handles[quality].write(json.dumps(out, ensure_ascii=False) + "\n")
            counts[quality]+=1
            total+=1
            if total % 500000 == 0:
                print(f"  {total} rows written", flush=True)
        # free chunk cache for this input
        chunk_cache.clear()

for q,h in handles.items():
    h.close()
print("TOTAL", total)
print("COUNTS", counts)
# write summary
summary = {"total_rows": total, "by_quality": counts, "source": "en_bn_decisions prod chunks"}
(ROOT/"data/unified/verified/en-bn/by_quality"/"summary.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
EOF