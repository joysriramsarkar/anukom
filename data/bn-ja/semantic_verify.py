#!/usr/bin/env python3
"""Semantic verification of the bn-ja batch-1 corpus (2,112 pairs).

Judges every bn<->ja pair individually (meaning, numbers, negation,
omission/addition, fluency in both languages, script contamination)
via the local OpenCode server. Resumable: appends verdicts to
semantic_verdicts.jsonl and skips ids already present.

Usage:
  python3 data/bn-ja/semantic_verify.py [--batch 20] [--workers 16]
"""
from __future__ import annotations

import argparse
import base64
import collections
import concurrent.futures
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data/bn-ja"
INPUT = DATA / "anukrom_bn_ja.jsonl"
OUT = DATA / "semantic_verdicts.jsonl"
AUTH_LOG = ROOT / "data/unified/verification_large/en-bn/.runtime/server_4300.log"
URL = "http://172.19.192.1:4300/api/experimental/generate"
MODEL = {"providerID": "opencode-go", "id": "beam-contributor"}

INSTRUCTIONS = """You are a rigorous Bengali<->Japanese translation quality evaluator.
Judge EVERY pair individually: meaning equivalence, facts, numbers, negation, omissions/additions, imagery/tone, fluency and naturalness in BOTH Bengali and Japanese, and script/language contamination.

Labels:
V = very_good: full meaning preserved in both languages (all facts/numbers/negation/imagery), fluent natural Bengali AND natural Japanese, no omissions/additions/errors.
M = medium: core meaning preserved but minor non-fatal issues (slightly stiff phrasing, small nuance shift, minor lexical choice); still valid parallel text.
R = rejected: meaning changed/mistranslated; wrong number/name/negation; significant omission/addition; unnatural or unreadable in either language; script contamination.

Output ONLY one line per input pair, in exact order, no markdown:
n|V
n|M|short specific reason
n|R|short specific reason

Pairs:
"""

_pw = re.search(r"server password\s+(\S+)", AUTH_LOG.read_text(encoding="utf-8", errors="replace")).group(1)
AUTH = base64.b64encode(("opencode:" + _pw).encode()).decode()
HEADERS = {"Authorization": "Basic " + AUTH, "Content-Type": "application/json"}
LABEL_RE = re.compile(r"^\s*\[?(\d+)\]?\s*[|:]\s*(V|M|R|very_good|medium|rejected)\b\s*(?:[|:]\s*(.*))?$", re.IGNORECASE)
VMAP = {"V": "very_good", "M": "medium", "R": "rejected", "VERY_GOOD": "very_good", "MEDIUM": "medium", "REJECTED": "rejected"}


def build_prompt(rows):
    body = "\n".join(f"[{i}] BN: {r['bn']}\nJA: {r['ja']}" for i, r in enumerate(rows))
    return INSTRUCTIONS + body


def call(prompt, timeout=300):
    body = json.dumps({"prompt": prompt, "model": MODEL}, ensure_ascii=False).encode()
    req = urllib.request.Request(URL, data=body, headers=HEADERS, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode())
    return payload.get("data", {}).get("text", "")


def parse(text, expected):
    out = {}
    for line in text.splitlines():
        m = LABEL_RE.match(line.strip().strip("*").strip())
        if not m:
            continue
        n = int(m.group(1))
        if 0 <= n < expected and n not in out:
            out[n] = (VMAP[m.group(2).upper()], (m.group(3) or "").strip()[:200])
    return out


def eval_batch(rows):
    pending = list(range(len(rows)))
    verdicts = {}
    for rnd in range(5):
        if not pending:
            break
        sub = [rows[i] for i in pending]
        try:
            text = call(build_prompt(sub))
        except Exception:
            time.sleep(3 + rnd * 3)
            continue
        if not text.strip():
            time.sleep(2)
            continue
        parsed = parse(text, len(sub))
        for k, (q, reason) in parsed.items():
            verdicts[pending[k]] = {"quality": q, "reason": reason or "ok"}
        pending = [i for i in range(len(rows)) if i not in verdicts]
        if pending:
            time.sleep(1 + rnd)
    missing = [rows[i]["id"] for i in pending]
    return verdicts, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", type=int, default=20)
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()

    rows = [json.loads(l) for l in INPUT.open(encoding="utf-8") if l.strip()]
    done = {}
    if OUT.exists():
        for l in OUT.open(encoding="utf-8"):
            if l.strip():
                o = json.loads(l)
                done[o["id"]] = o
    todo = [r for r in rows if r["id"] not in done]
    print(f"total={len(rows)} done={len(done)} todo={len(todo)} batch={args.batch} workers={args.workers}", flush=True)
    if not todo:
        print("ALL DONE")
        return
    batches = [todo[i:i + args.batch] for i in range(0, len(todo), args.batch)]
    t0 = time.time()
    failed = []
    with OUT.open("a", encoding="utf-8") as fout, concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(eval_batch, b): b for b in batches}
        for fut in concurrent.futures.as_completed(futs):
            verdicts, missing = fut.result()
            batch = futs[fut]
            for idx, v in verdicts.items():
                rec = {"id": batch[idx]["id"], "category": batch[idx]["category"], "quality": v["quality"], "reason": v["reason"]}
                fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fout.flush()
            failed.extend(missing)
    wall = time.time() - t0
    # final counts from file
    counts = collections.Counter()
    seen = {}
    for l in OUT.open(encoding="utf-8"):
        if l.strip():
            o = json.loads(l)
            seen[o["id"]] = o["quality"]
    for q in seen.values():
        counts[q] += 1
    print(f"wall={wall:.1f}s verified={len(seen)}/{len(rows)} counts={dict(counts)} failed_ids={failed[:20]} nfailed={len(failed)}", flush=True)


if __name__ == "__main__":
    main()
