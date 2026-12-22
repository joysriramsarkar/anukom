#!/usr/bin/env python3
"""Build the 100k very_good SFT dataset once en->bn verification has finished.

Waits (polling) for the verifier to exit, then collects 50k en->bn very_good
rows from the verified chunks, combines with the prepared CJK 50k pool,
dedups, shuffles and writes data/sft_100k_v1.jsonl.
"""
import json, pathlib, random, time, unicodedata, collections, os, subprocess
ROOT = pathlib.Path("/home/joy/projects/onucom")
PROGRESS = ROOT/"data/unified/reports/en_bn_decisions_multikey_progress.json"
WATCHDOG = ROOT/"data/unified/reports/en_bn_decisions_watchdog.json"
OUTDIR = ROOT/"data/unified/verification_large/en-bn/decisions/prod"
CjkPool = ROOT/"data/sft_cjk_50k.jsonl"
OUT = ROOT/"data/sft_100k_v1.jsonl"
SUMMARY = ROOT/"reports/sft_100k_v1_summary.json"
SEED = 42
random.seed(SEED)

def norm(s): return unicodedata.normalize("NFC", str(s)).strip()

def run_pids():
    try:
        out = subprocess.run(["ps","-eo","pid=,args="], capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return []
    pids=[]
    for line in out.splitlines():
        line=line.strip()
        if not line: continue
        pid_s,_,args=line.partition(" ")
        if "verify_en_bn_decisions.py" in args and "--run-label free-multikey" in args:
            try: pids.append(int(pid_s))
            except ValueError: pass
    return pids

def read_json(p):
    try: return json.loads(p.read_text(encoding="utf-8"))
    except Exception: return {}

def collect_en_bn_very_good(target=50000):
    rows=[]
    seen=set()
    for inp in ["en_bn_labse_high","en_bn_labse_borderline"]:
        base=OUTDIR/inp
        for p in sorted(base.rglob("*.jsonl")):
            for line in p.open(encoding="utf-8"):
                if not line.strip(): continue
                r=json.loads(line)
                if r.get("quality")!="very_good": continue
                # need source/target; reconstruct from chunk input? chunk files store source? Check keys.
                # The chunk records store 'id' and 'input_key' and 'line_index' but not source/target text!
                # We need to read the original input to get source/target.
                pass
    return rows

# The chunk records do NOT contain source/target text. We need to map back to input files.
# Build an index: input_key -> list of (source,target) by line index.
print("Building input index for en-bn (may take ~10s)...")
input_index={}
for inp in ["en_bn_labse_high","en_bn_labse_borderline"]:
    p=ROOT/"data/unified/filtered/en-bn"/f"{inp}.jsonl"
    idx={}
    li=0
    with p.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip(): continue
            r=json.loads(line)
            idx[li]=(r.get("source",""), r.get("target",""), r.get("id"))
            li+=1
    input_index[inp]=idx
    print(inp, len(idx), "rows indexed")

def collect_en_vg(target=50000):
    rows=[]
    seen=set()
    for inp in ["en_bn_labse_high","en_bn_labse_borderline"]:
        base=OUTDIR/inp
        for p in sorted(base.rglob("*.jsonl")):
            for line in p.open(encoding="utf-8"):
                if not line.strip(): continue
                r=json.loads(line)
                if r.get("quality")!="very_good": continue
                li=r.get("line_index")
                src,tgt,rid=input_index[inp].get(li, (None,None,None))
                if src is None: continue
                key=(norm(src), norm(tgt))
                if key in seen: continue
                seen.add(key)
                rows.append({"src_lang":"en","tgt_lang":"bn","source":norm(src),"target":norm(tgt),
                             "quality":"very_good","provenance":"en_bn_decisions"})
                if len(rows)>=target: 
                    return rows
    return rows

def main():
    # wait for verifier to finish (process gone) or done_chunks high enough
    print("Waiting for en-bn verification to finish...")
    while True:
        pids=run_pids()
        wd=read_json(WATCHDOG)
        pr=read_json(PROGRESS)
        done_chunks=wd.get("done_chunks", pr.get("done_chunks",0))
        state=wd.get("state","running")
        if (not pids and done_chunks>=11000) or state=="done":
            print("en-bn finished/done. done_chunks=",done_chunks)
            break
        print(f"  waiting... pids={pids} done_chunks={done_chunks} state={state}")
        time.sleep(120)
    # build
    en_rows=collect_en_vg(50000)
    print("collected en-bn very_good:", len(en_rows))
    # load cjk
    cjk=[json.loads(l) for l in CjkPool.open(encoding="utf-8") if l.strip()]
    print("cjk pool:", len(cjk))
    combined=en_rows+cjk
    # dedup across all
    seen=set(); final=[]
    for r in combined:
        k=(r["source"], r["target"])
        if k in seen: continue
        seen.add(k); final.append(r)
    random.shuffle(final)
    # trim to 100k
    final=final[:100000]
    with OUT.open("w",encoding="utf-8",newline="\n") as f:
        for r in final:
            f.write(json.dumps(r,ensure_ascii=False)+"\n")
    # counts
    from collections import Counter
    counts=Counter(r["src_lang"] for r in final)
    summary={"total":len(final),"by_src_lang":dict(counts),
             "en_collected":len(en_rows),"cjk_pool":len(cjk),"unique_after_dedup":len(seen)}
    SUMMARY.parent.mkdir(parents=True,exist_ok=True)
    SUMMARY.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()