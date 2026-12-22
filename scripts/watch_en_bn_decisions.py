#!/usr/bin/env python3
"""Watchdog for the en→bn Gemini Decisions multi-key verification run.

Checks every `--interval` seconds:
- the verifier process is alive;
- progress/API usage are moving (kills + resumes a stalled run);
- chunk files are complete (restarts on unexpected missing chunks);
- content-safety-blocked chunks are recorded but do not trigger restarts;
- disk space and per-key usage warnings.

It writes `data/unified/reports/en_bn_decisions_watchdog.json` and appends
events to `data/unified/reports/en_bn_decisions_watchdog.log`.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PROGRESS = REPO / "data/unified/reports/en_bn_decisions_multikey_progress.json"
USAGE = REPO / "data/unified/verification_large/en-bn/decisions/prod/api_usage.jsonl"
RUN_LOG = REPO / "data/unified/verification_large/en-bn/decisions/prod/free_multikey_run.log"
STATUS = REPO / "data/unified/reports/en_bn_decisions_watchdog.json"
WATCH_LOG = REPO / "data/unified/reports/en_bn_decisions_watchdog.log"
LAUNCH = REPO / "scripts/run_en_bn_decisions_multikey.sh"

OUT_DIR = REPO / "data/unified/verification_large/en-bn/decisions/prod"
INPUT_SPECS = {
    "en_bn_labse_high": 3_108_391,
    "en_bn_labse_borderline": 2_568_964,
}
TOTAL_ROWS = sum(INPUT_SPECS.values())
CHUNK_SIZE = 500
EXPECTED_CHUNKS = sum((n + CHUNK_SIZE - 1) // CHUNK_SIZE for n in INPUT_SPECS.values())
CONTENT_BLOCK_MARKER = "Input blocked"


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg: str) -> None:
    line = f"[{now_iso()}] {msg}"
    print(line, flush=True)
    WATCH_LOG.parent.mkdir(parents=True, exist_ok=True)
    with WATCH_LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def run_pids() -> list[int]:
    try:
        out = subprocess.run(
            ["ps", "-eo", "pid=,args="], capture_output=True, text=True, timeout=20
        ).stdout
    except Exception:
        return []
    pids = []
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        pid_s, _, args = line.partition(" ")
        if "verify_en_bn_decisions.py" in args and "--run-label free-multikey" in args:
            try:
                pids.append(int(pid_s))
            except ValueError:
                pass
    return pids


def last_usage_epoch() -> float | None:
    if not USAGE.exists():
        return None
    last = None
    try:
        with USAGE.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    last = line
        if last:
            return float(json.loads(last).get("at", 0))
    except Exception:
        return None
    return None


def missing_chunks() -> list[tuple[str, int]]:
    missing: list[tuple[str, int]] = []
    for key, rows in INPUT_SPECS.items():
        n = (rows + CHUNK_SIZE - 1) // CHUNK_SIZE
        base = OUT_DIR / key
        for idx in range(n):
            p = base / f"shard_{idx // 1000:03d}" / f"{key}_{idx:05d}.jsonl"
            if not p.exists():
                missing.append((key, idx))
    return missing


def max_existing_chunk() -> dict[str, int]:
    """Highest chunk index that exists per input (processing is sequential)."""
    out: dict[str, int] = {}
    for key, rows in INPUT_SPECS.items():
        n = (rows + CHUNK_SIZE - 1) // CHUNK_SIZE
        base = OUT_DIR / key
        highest = -1
        for idx in range(n):
            p = base / f"shard_{idx // 1000:03d}" / f"{key}_{idx:05d}.jsonl"
            if p.exists():
                highest = idx
        out[key] = highest
    return out


def content_blocked(progress: dict) -> set[tuple[str, int]]:
    """All content-safety-blocked chunks from progress plus the run log."""
    out: set[tuple[str, int]] = set()
    for item in progress.get("failed_chunk_details") or []:
        if CONTENT_BLOCK_MARKER in str(item.get("error", "")):
            out.add((str(item.get("input")), int(item.get("chunk", -1))))
    if RUN_LOG.exists():
        pattern = re.compile(
            r"\[FAILED\] (\S+) chunk (\d+): .*" + re.escape(CONTENT_BLOCK_MARKER)
        )
        try:
            with RUN_LOG.open(encoding="utf-8", errors="replace") as f:
                for line in f:
                    m = pattern.search(line)
                    if m:
                        out.add((m.group(1), int(m.group(2))))
        except Exception:
            pass
    return out


def write_status(status: dict) -> None:
    STATUS.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATUS.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, STATUS)


def start_run() -> int | None:
    if not LAUNCH.exists():
        log(f"launch script missing: {LAUNCH}")
        return None
    RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
    with RUN_LOG.open("a", encoding="utf-8") as logf:
        logf.write(f"\n=== watchdog restart {now_iso()} ===\n")
        logf.flush()
        proc = subprocess.Popen(
            ["bash", str(LAUNCH)],
            cwd=str(REPO),
            stdout=logf,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    log(f"started verifier pid={proc.pid}")
    return proc.pid


def stop_run(pids: list[int]) -> None:
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
            log(f"sent SIGTERM to pid={pid}")
        except ProcessLookupError:
            pass
    deadline = time.time() + 20
    while time.time() < deadline:
        if not run_pids():
            return
        time.sleep(1)
    for pid in run_pids():
        try:
            os.kill(pid, signal.SIGKILL)
            log(f"sent SIGKILL to pid={pid}")
        except ProcessLookupError:
            pass


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--interval", type=float, default=120.0)
    ap.add_argument("--stall-seconds", type=float, default=1200.0)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--no-restart", action="store_true")
    ap.add_argument("--max-hours", type=float, default=30.0)
    args = ap.parse_args()

    lock_path = REPO / "data/unified/reports/en_bn_decisions_watchdog.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_file = lock_path.open("w")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("another watchdog instance is already running; exiting", flush=True)
        return

    started = time.time()
    prev_done: int | None = None
    prev_ts: float | None = None
    restart_times: list[float] = []
    last_status: dict = read_json(STATUS)

    while True:
        progress = read_json(PROGRESS)
        pids = run_pids()
        missing = missing_chunks()
        highest = max_existing_chunk()
        blocked = content_blocked(progress)
        gaps = [
            m
            for m in missing
            if m not in blocked and m[1] < highest.get(m[0], -1)
        ]
        pending = [m for m in missing if m[1] > highest.get(m[0], -1)]
        done_chunks = EXPECTED_CHUNKS - len(missing)
        done_rows = min(TOTAL_ROWS, done_chunks * CHUNK_SIZE)

        now = time.time()
        rate_rows_per_min = None
        if prev_done is not None and prev_ts is not None and now > prev_ts:
            rate_rows_per_min = round((done_rows - prev_done) / ((now - prev_ts) / 60), 1)
        elif progress.get("elapsed_s"):
            rate_rows_per_min = round(
                progress.get("rows_done", 0) / (progress["elapsed_s"] / 60), 1
            )
        eta_hours = (
            round((TOTAL_ROWS - done_rows) / (rate_rows_per_min * 60), 1)
            if rate_rows_per_min and rate_rows_per_min > 0
            else None
        )

        usage_epoch = last_usage_epoch()
        progress_age = (
            round(now - float(progress["updated_at_epoch"]), 1)
            if progress.get("updated_at_epoch")
            else None
        )
        usage_age = round(now - usage_epoch, 1) if usage_epoch else None

        warnings: list[str] = []
        actions: list[str] = []

        if not pids:
            if not missing:
                status = {
                    "ts": now_iso(),
                    "state": "done",
                    "done_chunks": done_chunks,
                    "expected_chunks": EXPECTED_CHUNKS,
                    "missing_chunks": 0,
                    "content_blocked_chunks": len(blocked),
                    "done_rows": TOTAL_ROWS,
                    "total_rows": TOTAL_ROWS,
                    "rate_rows_per_min": rate_rows_per_min,
                }
                write_status(status)
                log(f"run complete: {done_chunks}/{EXPECTED_CHUNKS} chunks")
                return
            recent_restarts = [t for t in restart_times if now - t < 1800]
            if args.no_restart:
                warnings.append("verifier not running and chunks are missing")
            elif len(recent_restarts) >= 5:
                warnings.append(
                    f"not restarting: {len(recent_restarts)} restarts in last 30 min"
                )
            else:
                log(
                    f"verifier not running; missing={len(missing)} "
                    f"(blocked={len(blocked)}, pending={len(pending)}); restarting"
                )
                start_run()
                actions.append("restart")
                restart_times.append(now)
        else:
            if (
                progress_age is not None
                and progress_age > args.stall_seconds
                and (usage_age is None or usage_age > args.stall_seconds)
            ):
                warnings.append(
                    f"stalled: progress {progress_age:.0f}s, usage {usage_age}s old"
                )
                if not args.no_restart:
                    log(f"stalled; killing pids={pids} and resuming")
                    stop_run(pids)
                    start_run()
                    actions.append("stall-restart")
                    restart_times.append(now)

        key_stats = progress.get("key_stats") or {}
        if key_stats:
            idle = [k for k, v in key_stats.items() if int(v.get("api_calls", 0)) == 0]
            if idle and (progress.get("elapsed_s") or 0) > 600:
                warnings.append(f"keys with no calls: {', '.join(idle)}")
            calls = [int(v.get("api_calls", 0)) for v in key_stats.values()]
            if calls and max(calls) > 0 and min(calls) == 0:
                warnings.append("some keys are not being used")

        if gaps and (not pids or len(gaps) > 30):
            warnings.append(
                "gap chunks (failed or in-flight, below frontier): "
                + ", ".join(f"{k}:{i}" for k, i in gaps[:20])
            )

        try:
            free_gb = round(shutil.disk_usage(str(REPO)).free / 1e9, 2)
            if free_gb < 2:
                warnings.append(f"low disk space: {free_gb} GB")
        except Exception:
            free_gb = None

        status = {
            "ts": now_iso(),
            "state": "running" if pids else "stopped",
            "pids": pids,
            "done_chunks": done_chunks,
            "expected_chunks": EXPECTED_CHUNKS,
            "missing_chunks": len(missing),
            "gap_chunks": [f"{k}:{i}" for k, i in gaps[:50]],
            "pending_chunks": len(pending),
            "content_blocked_chunks": len(blocked),
            "done_rows": done_rows,
            "total_rows": TOTAL_ROWS,
            "remaining_rows": TOTAL_ROWS - done_rows,
            "rate_rows_per_min": rate_rows_per_min,
            "eta_hours": eta_hours,
            "progress_age_s": progress_age,
            "usage_age_s": usage_age,
            "progress_rows_done": progress.get("rows_done"),
            "progress_failed_chunks": progress.get("failed_chunks"),
            "api_calls": (progress.get("usage") or {}).get("api_calls"),
            "input_tokens": (progress.get("usage") or {}).get("input_tokens"),
            "key_stats": key_stats,
            "free_disk_gb": free_gb,
            "warnings": warnings,
            "actions": actions,
            "restarts_last_24h": sum(1 for t in restart_times if now - t < 86400),
        }
        write_status(status)
        log(
            "status "
            + json.dumps(
                {
                    k: status[k]
                    for k in [
                        "state",
                        "done_chunks",
                        "missing_chunks",
                        "content_blocked_chunks",
                        "rate_rows_per_min",
                        "eta_hours",
                        "warnings",
                        "actions",
                    ]
                },
                ensure_ascii=False,
            )
        )

        if args.once:
            return
        if args.max_hours and now - started > args.max_hours * 3600:
            log(f"watchdog max-hours reached ({args.max_hours}h); exiting")
            return
        prev_done, prev_ts = done_rows, now
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
