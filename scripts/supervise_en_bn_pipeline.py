#!/usr/bin/env python3
"""Detached supervisor for the full en→bn verification pipeline.

Waits for an optional already-running verification PID, then resumes the worker
until all chunks are complete, and finally runs validation/merge + reports.
Designed to survive transient OpenCode server overloads by relaunching the
resumable worker and retrying failed chunks from the last checkpoint.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "data/unified/verification_large/en-bn"
RUNTIME = BASE / ".runtime"
PROGRESS = ROOT / "data/unified/reports/en_bn_verification_progress.json"
DONE_MARKER = RUNTIME / "pipeline_done.json"

WORKER_ARGS = [
    "scripts/run_en_bn_verification.py",
    "--server-url",
    "http://172.19.192.1:4200/api/experimental/generate",
    "--auth-log",
    str(RUNTIME / "server_4200.log"),
    "--model-provider",
    "google",
    "--model-id",
    "gemma-4-31b-it",
    "--variant",
    "",
    "--workers",
    "4",
    "--sub-batch",
    "100",
    "--rpm",
    "1.4",
    "--chunk-size",
    "100",
    "--progress-interval",
    "30",
    "--timeout",
    "600",
]


def log(msg: str) -> None:
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)


def read_progress() -> dict:
    try:
        return json.loads(PROGRESS.read_text(encoding="utf-8"))
    except Exception:
        return {}


def pid_is_worker(pid: int) -> bool:
    p = Path(f"/proc/{pid}/cmdline")
    try:
        return p.exists() and b"run_en_bn_verification.py" in p.read_bytes()
    except Exception:
        return False


def is_done(pr: dict) -> bool:
    return bool(
        pr.get("complete")
        and int(pr.get("completed_chunks", 0)) == int(pr.get("total_chunks", -1))
        and int(pr.get("completed_rows", 0)) == int(pr.get("total", -1))
        and not pr.get("failed_chunks_count")
    )


def run_cmd(args: list[str], label: str, timeout: float | None = None) -> int:
    log(f"RUN {label}: {' '.join(args)}")
    rc = subprocess.call(args, cwd=str(ROOT), timeout=timeout)
    log(f"DONE {label}: rc={rc}")
    return rc


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait-pid", type=int, default=None)
    parser.add_argument("--max-worker-restarts", type=int, default=100)
    parser.add_argument("--restart-delay", type=float, default=30.0)
    args = parser.parse_args()

    if args.wait_pid:
        log(f"waiting for existing worker pid={args.wait_pid}")
        while pid_is_worker(args.wait_pid):
            time.sleep(15)
        log(f"existing worker pid={args.wait_pid} exited")

    restarts = 0
    while True:
        pr = read_progress()
        log(
            "checkpoint: "
            + json.dumps(
                {
                    "completed_rows": pr.get("completed_rows"),
                    "completed_chunks": pr.get("completed_chunks"),
                    "total_chunks": pr.get("total_chunks"),
                    "failed_chunks_count": pr.get("failed_chunks_count"),
                    "recent_rate_rows_per_sec": pr.get("recent_rate_rows_per_sec"),
                    "eta_hours_at_recent_rate": pr.get("eta_hours_at_recent_rate"),
                },
                ensure_ascii=False,
            )
        )
        if is_done(pr):
            log("worker checkpoint reports all chunks complete")
            break
        if restarts >= args.max_worker_restarts:
            log(f"FATAL: exhausted {args.max_worker_restarts} worker restarts")
            raise SystemExit(2)
        restarts += 1
        log(f"starting/resuming worker (attempt {restarts})")
        rc = run_cmd([sys.executable, *WORKER_ARGS], "worker")
        pr = read_progress()
        if is_done(pr):
            log("worker completed all chunks")
            break
        log(
            f"worker exited rc={rc} without completion; "
            f"completed_chunks={pr.get('completed_chunks')} "
            f"failed={pr.get('failed_chunks_count')}; "
            f"sleeping {args.restart_delay:.0f}s before resume"
        )
        time.sleep(args.restart_delay)

    # Finalizer first validates every chunk against canonical rows before writing.
    rc = run_cmd(
        [sys.executable, "scripts/finalize_en_bn_verification.py", "--progress-live"],
        "finalizer",
    )
    if rc != 0:
        log("FATAL: finalizer failed validation; not writing reports")
        raise SystemExit(3)
    for script, label in [
        ("scripts/write_en_bn_report.py", "report"),
        ("scripts/write_unified_readme.py", "readme"),
        ("scripts/verify_unified_structure.py", "structure-validator"),
    ]:
        rc = run_cmd([sys.executable, script], label)
        if rc != 0:
            log(f"FATAL: {label} failed rc={rc}")
            raise SystemExit(4)

    DONE_MARKER.write_text(
        json.dumps(
            {
                "ok": True,
                "finished_at_epoch": int(time.time()),
                "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "progress": read_progress(),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    log(f"PIPELINE COMPLETE marker={DONE_MARKER}")


if __name__ == "__main__":
    main()
