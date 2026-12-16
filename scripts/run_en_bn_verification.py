#!/usr/bin/env python3
"""Resumable parallel semantic verification of the cleaned English→Bengali corpus.

Processing layout:
- The canonical input `data/unified/by_language/en-bn/en_bn.jsonl` is indexed by
  byte offsets into fixed-size chunks (`--chunk-size`, default 100 rows).
- Each worker reads one chunk and splits it into small API sub-batches
  (`--sub-batch`, default 10 rows). Small prompts keep per-pair judgments honest,
  avoid output truncation, and make repair rounds cheap.
- Each API call uses the local OpenCode HTTP server's stateless
  `POST /api/experimental/generate` endpoint with an explicit provider/model
  reference. Verdicts use a compact tag line format (`n|V`, `n|M|reason`,
  `n|R|reason`) which is parsed, validated, and repaired if rows are missing.
- Completed chunks are atomically written under
  `data/unified/verification_large/en-bn/verdicts/shard_XXX/en_XXXXX.jsonl`.
  Each verdict line is keyed by 0-based global `row_index` (NOT original `id`,
  because 94 `id` values are duplicated in this corpus) and carries the original
  `id`, `quality`, `reason`, and `issues` fields.
- Progress is checkpointed in `data/unified/reports/en_bn_verification_progress.json`
  and `data/unified/verification_large/en-bn/chunk_stats.jsonl`.
- Re-running the script resumes completed chunks; a file lock prevents two
  orchestrators from mutating the same output directory.

Run under nohup/setsid for a long production run.
"""
from __future__ import annotations

import argparse
import base64
import collections
import fcntl
import hashlib
import json
import os
import queue
import random
import re
import signal
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "data/unified/by_language/en-bn/en_bn.jsonl"
BASE = ROOT / "data/unified/verification_large/en-bn"
VERDICTS = BASE / "verdicts"
RUNTIME = BASE / ".runtime"
INDEX_PATH = BASE / "chunk_index.json"
STATS_PATH = BASE / "chunk_stats.jsonl"
PROGRESS_PATH = ROOT / "data/unified/reports/en_bn_verification_progress.json"
DEFAULT_AUTH_LOG = RUNTIME / "server_4200.log"
DEFAULT_LOCK_PATH = RUNTIME / "run.lock"
QUALITIES = ("very_good", "medium", "rejected")
VALID_QUALITIES = set(QUALITIES)
PROMPT_VERSION = "en-bn-compact-v1"

INSTRUCTIONS = """You are a rigorous English→Bengali translation quality evaluator.
Judge EVERY pair individually for semantic equivalence, checking meaning, facts, numbers, names, negation, omissions/additions, nuance, grammar/fluency, and foreign-script/language contamination. Do not batch-guess.

Labels:
V = very_good: full meaning preserved (all facts/numbers/negation/entities/nuance), fluent natural Bengali, no omissions/additions/errors; minor subjective style preference allowed.
M = medium: core meaning mostly preserved but non-fatal issues: literal/stiff/unnatural phrasing, register mismatch, small nuance loss/addition not changing main facts, minor awkwardness, or minor punctuation/format issue; still valid for training.
R = rejected: meaning changed or mistranslated; wrong number/entity/negation; significant omission/addition/hallucination; nonsense/unreadable; wrong language or foreign-script text leaked into a side in a way that corrupts it; severe grammar; repetition/duplication; fundamentally wrong translation.

Notes:
- Common established acronyms/product names/loanwords (DNA, AI, GPS, EU, Wi-Fi, WhatsApp, Facebook, YouTube, etc.) are NOT errors.
- If Bengali contains unexplained English/foreign text replacing Bengali words, or source contains random wrong-language text, reject.
- Pure transliteration of a proper name into Bengali is fine; content-changing number/name/negation errors are rejected.

Input rows are numbered [n] with EN and BN lines. Output ONLY one line per input row in exact order, no markdown/code fences/extra text:
n|V
n|M|short specific reason
n|R|short specific reason
Reasons max 20 words, no pipe or tab characters. Every n must appear exactly once in order.

INPUT:
"""

_COMPACT_RE = re.compile(
    r"^\s*(?:[-*•]\s*)?(?:\[|\()?\s*(\d+)\s*(?:\]|\))?\s*[\|:\-–—.]?\s*"
    r"(very_good|medium|rejected|V|M|R)(?!\w)\s*(?:[\|:\-–—]\s*)?(.*)$",
    re.IGNORECASE,
)
_LABEL_TO_QUALITY = {
    "V": "very_good",
    "M": "medium",
    "R": "rejected",
    "VERY_GOOD": "very_good",
    "MEDIUM": "medium",
    "REJECTED": "rejected",
}
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u2028\u2029]")


class ChunkError(RuntimeError):
    pass


def prompt_sha256() -> str:
    return hashlib.sha256(INSTRUCTIONS.encode("utf-8")).hexdigest()


def clean_for_prompt(s: object) -> str:
    if s is None:
        return ""
    text = str(s).replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return _CONTROL_RE.sub(" ", text)


def truncate_words(text: str, limit: int = 30) -> str:
    words = text.split()
    return " ".join(words[:limit])


def read_password(path: Path, explicit: str | None = None) -> str:
    if explicit:
        return explicit.strip()
    try:
        txt = path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise RuntimeError(f"auth log not found: {path}")
    m = re.search(r"server password\s+(\S+)", txt)
    if not m:
        raise RuntimeError(f"server password not found in {path}")
    return m.group(1).strip()


def build_index(chunk_size: int) -> dict:
    print(f"building chunk index for {INPUT} (chunk_size={chunk_size})...", flush=True)
    t0 = time.time()
    offsets = [0]
    pos = 0
    rows = 0
    with INPUT.open("rb", buffering=1024 * 1024) as f:
        while True:
            line = f.readline()
            if not line:
                break
            pos += len(line)
            rows += 1
            if rows % chunk_size == 0:
                offsets.append(pos)
    size = INPUT.stat().st_size
    while len(offsets) > 1 and offsets[-1] >= size:
        offsets.pop()
    total_chunks = (rows + chunk_size - 1) // chunk_size
    if len(offsets) != total_chunks:
        raise RuntimeError(
            f"index offset count {len(offsets)} != total chunks {total_chunks}"
        )
    idx = {
        "input": str(INPUT.relative_to(ROOT)),
        "total_rows": rows,
        "chunk_size": chunk_size,
        "total_chunks": total_chunks,
        "offsets": offsets,
        "prompt_version": PROMPT_VERSION,
        "prompt_sha256": prompt_sha256(),
        "built_epoch": int(time.time()),
    }
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = INDEX_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, INDEX_PATH)
    print(
        f"built index: rows={rows:,} chunks={total_chunks:,} in {time.time()-t0:.1f}s",
        flush=True,
    )
    return idx


def load_or_build_index(chunk_size: int) -> dict:
    if INDEX_PATH.exists():
        try:
            idx = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
            if (
                idx.get("chunk_size") == chunk_size
                and idx.get("total_chunks") == len(idx.get("offsets", []))
                and INPUT.exists()
                and idx.get("total_rows", 0) > 0
            ):
                return idx
        except Exception:
            pass
    return build_index(chunk_size)


def verdict_path(chunk_idx: int) -> Path:
    return VERDICTS / f"shard_{chunk_idx // 1000:03d}" / f"en_{chunk_idx:05d}.jsonl"


def parse_labels_line(line: str) -> dict | None:
    s = line.strip()
    if not s or s.startswith("```"):
        return None
    if s.startswith("**") and s.endswith("**") and len(s) > 4:
        s = s[2:-2].strip()
    s = s.strip("`").strip()
    if not s:
        return None
    m = _COMPACT_RE.match(s)
    if m:
        n = int(m.group(1))
        label = m.group(2)
        quality = _LABEL_TO_QUALITY[label.upper()]
        reason = (m.group(3) or "").strip()
        issues: list[str] = []
    else:
        if not s.startswith("{"):
            return None
        try:
            obj = json.loads(s)
        except Exception:
            return None
        if not isinstance(obj, dict):
            return None
        try:
            n = int(obj.get("n"))
        except Exception:
            return None
        qraw = str(obj.get("quality", "")).strip().lower()
        if qraw not in VALID_QUALITIES:
            return None
        quality = qraw
        reason = str(obj.get("reason", "ok")).strip()
        raw_issues = obj.get("issues", [])
        issues = [str(x) for x in raw_issues] if isinstance(raw_issues, list) else []
    if quality == "very_good":
        reason = "ok"
        issues = []
    else:
        reason = truncate_words(" ".join(str(reason).split()), 30) or "quality issue"
        issues = [
            truncate_words(" ".join(str(x).split()), 8)
            for x in issues[:10]
            if str(x).strip()
        ]
    return {"n": n, "quality": quality, "reason": reason, "issues": issues}


def parse_verdict_text(text: str, allowed_ns: set[int]) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("```"):
            continue
        parsed = parse_labels_line(line)
        if parsed is None:
            continue
        n = parsed["n"]
        if n not in allowed_ns or n in out:
            continue
        out[n] = parsed
    return out


def build_prompt(labeled_rows: list[tuple[int, str, str]]) -> str:
    body = "\n".join(
        f"[{n}] EN: {clean_for_prompt(src)}\nBN: {clean_for_prompt(tgt)}"
        for n, src, tgt in labeled_rows
    )
    return INSTRUCTIONS + body


class ApiClient:
    def __init__(
        self,
        url: str,
        auth_log: Path,
        explicit_password: str | None,
        model_provider: str,
        model_id: str,
        variant: str | None,
        timeout: float,
        call_attempts: int,
        rpm: float | None = None,
    ) -> None:
        self.url = url
        self.auth_log = auth_log
        self.explicit_password = explicit_password
        self.password = read_password(auth_log, explicit_password)
        self.model: dict = {"providerID": model_provider, "id": model_id}
        if variant:
            self.model["variant"] = variant
        self.timeout = timeout
        self.call_attempts = call_attempts
        self._lock = threading.Lock()
        self._min_interval = (60.0 / rpm) if rpm else 0.0
        self._rate_lock = threading.Lock()
        self._next_allowed = 0.0

    def _acquire_slot(self) -> None:
        """Global pacing across threads to stay under a requests-per-minute limit."""
        if self._min_interval <= 0:
            return
        with self._rate_lock:
            now = time.time()
            wait = max(0.0, self._next_allowed - now)
            self._next_allowed = max(now, self._next_allowed) + self._min_interval
        if wait > 0:
            time.sleep(wait)

    def refresh_password(self) -> str:
        with self._lock:
            try:
                self.password = read_password(self.auth_log, self.explicit_password)
            except Exception:
                pass
            return self.password

    def _call_once(self, prompt: str) -> str:
        body = json.dumps(
            {"prompt": prompt, "model": self.model}, ensure_ascii=False
        ).encode("utf-8")
        auth = base64.b64encode(f"opencode:{self.password}".encode()).decode()
        req = urllib.request.Request(
            self.url,
            data=body,
            headers={
                "Authorization": "Basic " + auth,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        text = payload.get("data", {}).get("text")
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError(f"empty model response: {str(payload)[:300]}")
        return text

    def call(self, prompt: str) -> str:
        last_err: Exception | None = None
        for attempt in range(self.call_attempts):
            self._acquire_slot()
            try:
                return self._call_once(prompt)
            except urllib.error.HTTPError as e:
                try:
                    err_body = e.read().decode("utf-8", errors="replace")[:500]
                except Exception:
                    err_body = ""
                last_err = RuntimeError(f"HTTP {e.code}: {err_body}")
                if e.code == 401 and attempt < self.call_attempts - 1:
                    self.refresh_password()
                elif e.code in (400, 404, 422):
                    # Non-retryable request/model error.
                    if attempt >= self.call_attempts - 1:
                        raise last_err
            except Exception as e:  # network timeout/connection errors
                last_err = e
            if attempt < self.call_attempts - 1:
                delay = min(90.0, (2.0 ** attempt) * 3.0) + random.uniform(0, 2.0)
                time.sleep(delay)
        assert last_err is not None
        raise last_err


class WorkerState:
    def __init__(
        self,
        total_rows: int,
        total_chunks: int,
        chunk_size: int,
        counts: dict[str, int],
        completed_chunks: int,
        args: argparse.Namespace,
    ) -> None:
        self.lock = threading.Lock()
        self.total_rows = total_rows
        self.total_chunks = total_chunks
        self.chunk_size = chunk_size
        self.completed_rows = sum(counts.values())
        self.completed_chunks = completed_chunks
        self.counts = collections.Counter({q: counts.get(q, 0) for q in QUALITIES})
        self.errors: list[dict] = []
        self.failed: dict[int, dict] = {}
        self.stop = threading.Event()
        self.started = time.time()
        self.last_progress_time = 0.0
        self.last_progress_rows = self.completed_rows
        self.rate_rows_per_sec = 0.0
        self.args = args
        self.completed: set[int] = set()
        self._last_rate_time = self.started

    def mark_chunk(self, chunk_idx: int, nrows: int, chunk_counts: dict[str, int]) -> None:
        with self.lock:
            if chunk_idx in self.completed:
                return
            self.completed.add(chunk_idx)
            self.completed_chunks += 1
            self.completed_rows += nrows
            for q in QUALITIES:
                self.counts[q] += int(chunk_counts.get(q, 0))
            self.failed.pop(chunk_idx, None)

    def add_error(self, chunk_idx: int, attempt: int, err: str) -> None:
        with self.lock:
            self.errors.append(
                {
                    "chunk": chunk_idx,
                    "attempt": attempt,
                    "error": err[:300],
                    "at": int(time.time()),
                }
            )
            if len(self.errors) > 200:
                del self.errors[:-200]

    def mark_failed(self, chunk_idx: int, err: str) -> None:
        with self.lock:
            self.failed[chunk_idx] = {
                "chunk": chunk_idx,
                "error": err[:500],
                "at": int(time.time()),
            }

    def write_progress(self, force: bool = False) -> dict:
        now = time.time()
        with self.lock:
            if not force and now - self.last_progress_time < self.args.progress_interval:
                return {}
            self.last_progress_time = now
            done_rows = self.completed_rows
            elapsed = max(1e-6, now - self.started)
            delta_rows = done_rows - self.last_progress_rows
            delta_t = max(1e-6, now - self._last_rate_time)
            inst_rate = delta_rows / delta_t if delta_t > 0 else 0.0
            if inst_rate > 0:
                self.rate_rows_per_sec = 0.5 * self.rate_rows_per_sec + 0.5 * inst_rate
            self.last_progress_rows = done_rows
            self._last_rate_time = now
            overall_rate = done_rows / elapsed
            rate = self.rate_rows_per_sec or overall_rate
            pending_rows = max(0, self.total_rows - done_rows)
            eta_hours = pending_rows / rate / 3600 if rate > 0 else None
            progress = {
                "total": self.total_rows,
                "completed_rows": done_rows,
                "pending_rows": pending_rows,
                "completed_chunks": self.completed_chunks,
                "total_chunks": self.total_chunks,
                "chunk_size": self.chunk_size,
                "counts": dict(self.counts),
                "workers": self.args.workers,
                "sub_batch": self.args.sub_batch,
                "model": f"{self.args.model_provider}/{self.args.model_id}"
                + (f"#{self.args.variant}" if self.args.variant else ""),
                "prompt_version": PROMPT_VERSION,
                "prompt_sha256": prompt_sha256(),
                "server_url": self.args.server_url,
                "overall_rate_rows_per_sec": round(overall_rate, 3),
                "recent_rate_rows_per_sec": round(rate, 3),
                "eta_hours_at_recent_rate": round(eta_hours, 2)
                if eta_hours is not None
                else None,
                "failed_chunks_count": len(self.failed),
                "failed_chunks": list(self.failed.values())[:50],
                "errors": self.errors[-50:],
                "updated_at_epoch": int(now),
                "complete": self.completed_chunks == self.total_chunks
                and not self.failed,
            }
        PROGRESS_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = PROGRESS_PATH.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(progress, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp, PROGRESS_PATH)
        return progress


class Worker:
    def __init__(
        self,
        args: argparse.Namespace,
        index: dict,
        state: WorkerState,
        stats_lock: threading.Lock,
    ) -> None:
        self.args = args
        self.offsets = index["offsets"]
        self.total_rows = index["total_rows"]
        self.chunk_size = index["chunk_size"]
        self.state = state
        self.stats_lock = stats_lock
        self.input_fh = INPUT.open("rb", buffering=1024 * 1024)
        self.client = ApiClient(
            args.server_url,
            args.auth_log,
            args.password,
            args.model_provider,
            args.model_id,
            args.variant,
            args.timeout,
            args.call_attempts,
            args.rpm,
        )

    def expected_rows(self, chunk_idx: int) -> int:
        start = chunk_idx * self.chunk_size
        return min(self.chunk_size, self.total_rows - start)

    def read_chunk(self, chunk_idx: int) -> list[dict]:
        nrows = self.expected_rows(chunk_idx)
        start = chunk_idx * self.chunk_size
        self.input_fh.seek(self.offsets[chunk_idx])
        rows: list[dict] = []
        for i in range(nrows):
            line = self.input_fh.readline()
            if not line:
                raise ChunkError(f"unexpected EOF reading chunk {chunk_idx} row {i}")
            try:
                r = json.loads(line.decode("utf-8"))
            except Exception as e:
                raise ChunkError(f"bad input JSON in chunk {chunk_idx} row {i}: {e}")
            rows.append(
                {
                    "row_index": start + i,
                    "id": r.get("id"),
                    "source": r.get("source", ""),
                    "target": r.get("target", ""),
                }
            )
        if len(rows) != nrows:
            raise ChunkError(f"short read chunk {chunk_idx}")
        return rows

    def evaluate_batch(self, batch: list[dict]) -> list[dict]:
        n = len(batch)
        verdicts: dict[int, dict] = {}
        pending = list(range(n))
        repair_rounds = self.args.repair_rounds
        for rnd in range(repair_rounds):
            if not pending:
                break
            labeled = [
                (k, batch[idx]["source"], batch[idx]["target"])
                for k, idx in enumerate(pending)
            ]
            prompt = build_prompt(labeled)
            text = self.client.call(prompt)
            parsed = parse_verdict_text(text, set(range(len(pending))))
            for k, v in parsed.items():
                verdicts[pending[k]] = v
            pending = [idx for idx in range(n) if idx not in verdicts]
            if pending and rnd < repair_rounds - 1:
                time.sleep(min(15.0, 1.0 * (rnd + 1)) + random.uniform(0, 0.5))
        if pending:
            raise ChunkError(
                f"missing {len(pending)}/{n} verdicts in sub-batch after "
                f"{repair_rounds} rounds (indices {pending[:5]})"
            )
        return [verdicts[i] for i in range(n)]

    def process_chunk(self, chunk_idx: int) -> dict[str, int]:
        rows = self.read_chunk(chunk_idx)
        all_verdicts: list[dict] = []
        for base in range(0, len(rows), self.args.sub_batch):
            batch = rows[base : base + self.args.sub_batch]
            try:
                all_verdicts.extend(self.evaluate_batch(batch))
            except Exception as e:
                raise ChunkError(
                    f"chunk {chunk_idx} sub-batch at row {base}: {type(e).__name__}: {e}"
                ) from e
        if len(all_verdicts) != len(rows):
            raise ChunkError(f"chunk {chunk_idx}: verdict count mismatch")
        counts = collections.Counter()
        lines: list[str] = []
        for row, v in zip(rows, all_verdicts):
            counts[v["quality"]] += 1
            out = {
                "row_index": row["row_index"],
                "id": row["id"],
                "quality": v["quality"],
                "reason": v["reason"],
                "issues": v["issues"],
            }
            lines.append(json.dumps(out, ensure_ascii=False))
        path = verdict_path(chunk_idx)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(
            f".{path.name}.tmp.{os.getpid()}.{threading.get_ident()}"
        )
        with tmp.open("w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        stats = {
            "chunk": chunk_idx,
            "rows": len(rows),
            "counts": {q: int(counts.get(q, 0)) for q in QUALITIES},
        }
        with self.stats_lock:
            with STATS_PATH.open("a", encoding="utf-8") as sf:
                sf.write(json.dumps(stats, ensure_ascii=False) + "\n")
                sf.flush()
        return stats["counts"]


def scan_existing_chunks(total_chunks: int) -> set[int]:
    found: set[int] = set()
    if not VERDICTS.exists():
        return found
    for shard in VERDICTS.iterdir():
        if not shard.is_dir():
            continue
        for p in shard.iterdir():
            m = re.fullmatch(r"en_(\d+)\.jsonl", p.name)
            if not m:
                continue
            idx = int(m.group(1))
            if idx < total_chunks and p.stat().st_size > 0:
                found.add(idx)
    return found


def load_stats() -> dict[int, dict]:
    entries: dict[int, dict] = {}
    if not STATS_PATH.exists():
        return entries
    with STATS_PATH.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                entries[int(obj["chunk"])] = obj
            except Exception:
                continue
    return entries


def validate_verdict_file(p: Path, idx: int, expected: int, chunk_size: int) -> dict[int, int] | None:
    """Return quality counts if the verdict file is structurally valid for chunk idx."""
    counts: collections.Counter = collections.Counter()
    n = 0
    try:
        with p.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                if obj.get("row_index") != idx * chunk_size + n:
                    return None
                q = obj.get("quality")
                if q not in VALID_QUALITIES:
                    return None
                if not isinstance(obj.get("reason"), str):
                    return None
                if not isinstance(obj.get("issues"), list):
                    return None
                counts[q] += 1
                n += 1
    except Exception:
        return None
    if n != expected:
        return None
    return {q: int(counts.get(q, 0)) for q in QUALITIES}


def reconstruct_missing_stats(total_rows: int, chunk_size: int) -> tuple[dict[int, dict], list[int]]:
    """Validate existing verdict files and reconcile chunk_stats.jsonl."""
    total_chunks = (total_rows + chunk_size - 1) // chunk_size
    stats = load_stats()
    existing = scan_existing_chunks(total_chunks)
    reconstructed: dict[int, dict] = {}
    missing_stats = sorted(set(existing) - set(stats))
    for idx in missing_stats:
        p = verdict_path(idx)
        expected = min(chunk_size, total_rows - idx * chunk_size)
        counts = validate_verdict_file(p, idx, expected, chunk_size)
        if counts is None:
            existing.discard(idx)
            try:
                p.unlink()
            except Exception:
                pass
            continue
        entry = {"chunk": idx, "rows": expected, "counts": counts}
        reconstructed[idx] = entry
        stats[idx] = entry
    for idx in list(stats):
        if idx not in existing or idx >= total_chunks:
            stats.pop(idx, None)
    for idx in list(existing):
        st = stats.get(idx)
        if st is None:
            existing.discard(idx)
            continue
        expected = min(chunk_size, total_rows - idx * chunk_size)
        if int(st.get("rows", -1)) != expected:
            existing.discard(idx)
            stats.pop(idx, None)
            try:
                verdict_path(idx).unlink()
            except Exception:
                pass
    if reconstructed:
        with STATS_PATH.open("a", encoding="utf-8") as sf:
            for idx in sorted(reconstructed):
                if idx in existing and stats.get(idx) is reconstructed[idx]:
                    sf.write(json.dumps(stats[idx], ensure_ascii=False) + "\n")
    return stats, sorted(existing)


def worker_main(
    worker_id: int,
    work_q: queue.Queue,
    worker_factory,
    state: WorkerState,
    args: argparse.Namespace,
) -> None:
    try:
        worker = worker_factory(worker_id)
    except Exception as e:
        state.add_error(-1, 0, f"worker {worker_id} init failed: {e!r}")
        return
    while not state.stop.is_set():
        try:
            chunk_idx = work_q.get_nowait()
        except queue.Empty:
            break
        attempts = 0
        while attempts < args.chunk_attempts and not state.stop.is_set():
            attempts += 1
            try:
                counts = worker.process_chunk(chunk_idx)
                state.mark_chunk(chunk_idx, worker.expected_rows(chunk_idx), counts)
                break
            except Exception as e:
                state.add_error(chunk_idx, attempts, f"{type(e).__name__}: {e}")
                if attempts >= args.chunk_attempts:
                    state.mark_failed(chunk_idx, f"{type(e).__name__}: {e}")
                    break
                time.sleep(
                    min(60.0, 3.0 * (2 ** (attempts - 1))) + random.uniform(0, 2.0)
                )
        work_q.task_done()


def acquire_lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = path.open("a+", encoding="utf-8")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        fh.seek(0)
        print(
            f"another verification run appears to be active (lock {path}, "
            f"pid={fh.read().strip()}); refusing to start",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(3)
    fh.seek(0)
    fh.truncate()
    fh.write(f"{os.getpid()}\n")
    fh.flush()
    return fh


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--chunk-size", type=int, default=100)
    parser.add_argument("--sub-batch", type=int, default=100)
    parser.add_argument(
        "--server-url",
        default="http://172.19.192.1:4200/api/experimental/generate",
    )
    parser.add_argument("--auth-log", type=Path, default=DEFAULT_AUTH_LOG)
    parser.add_argument("--password", default=None)
    parser.add_argument("--model-provider", default="google")
    parser.add_argument("--model-id", default="gemma-4-31b-it")
    parser.add_argument("--variant", default="")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--progress-interval", type=float, default=10.0)
    parser.add_argument("--call-attempts", type=int, default=5)
    parser.add_argument(
        "--rpm",
        type=float,
        default=None,
        help="Global requests-per-minute cap shared by all workers",
    )
    parser.add_argument("--repair-rounds", type=int, default=4)
    parser.add_argument("--chunk-attempts", type=int, default=3)
    parser.add_argument("--retry-rounds", type=int, default=3)
    parser.add_argument("--retry-delay", type=float, default=30.0)
    parser.add_argument("--start-chunk", type=int, default=0)
    parser.add_argument("--end-chunk", type=int, default=None)
    parser.add_argument("--limit-chunks", type=int, default=None)
    parser.add_argument("--lock-file", type=Path, default=DEFAULT_LOCK_PATH)
    args = parser.parse_args()
    args.auth_log = (
        args.auth_log if args.auth_log.is_absolute() else ROOT / args.auth_log
    )
    args.lock_file = (
        args.lock_file if args.lock_file.is_absolute() else ROOT / args.lock_file
    )
    if not INPUT.exists():
        raise SystemExit(f"input file missing: {INPUT}")
    if (
        args.workers < 1
        or args.chunk_size < 1
        or args.sub_batch < 1
        or args.sub_batch > args.chunk_size
    ):
        raise SystemExit(
            "workers/chunk-size/sub-batch must be positive and sub-batch <= chunk-size"
        )

    lock_fh = acquire_lock(args.lock_file)
    try:
        index = load_or_build_index(args.chunk_size)
        total_rows = int(index["total_rows"])
        chunk_size = int(index["chunk_size"])
        total_chunks = int(index["total_chunks"])
        stats, existing = reconstruct_missing_stats(total_rows, chunk_size)
        total_counts = {q: 0 for q in QUALITIES}
        for idx in existing:
            st = stats.get(idx)
            if not st:
                continue
            for q in QUALITIES:
                total_counts[q] += int(st.get("counts", {}).get(q, 0))
        completed_chunks = len(existing)
        state = WorkerState(
            total_rows, total_chunks, chunk_size, total_counts, completed_chunks, args
        )
        state.completed.update(existing)

        start = max(0, args.start_chunk)
        end = total_chunks if args.end_chunk is None else min(total_chunks, args.end_chunk)
        pending_all = [i for i in range(start, end) if i not in state.completed]
        if args.limit_chunks is not None:
            pending_all = pending_all[: args.limit_chunks]
        print(
            f"en-bn verification: total_chunks={total_chunks:,} existing={len(existing):,} "
            f"pending_selected={len(pending_all):,} workers={args.workers} "
            f"chunk_size={chunk_size} sub_batch={args.sub_batch} "
            f"model={args.model_provider}/{args.model_id}"
            + (f"#{args.variant}" if args.variant else ""),
            flush=True,
        )
        state.write_progress(force=True)

        stop_flag = {"interrupted": False}

        def handle_signal(signum, frame):
            stop_flag["interrupted"] = True
            state.stop.set()
            print(
                f"received signal {signum}; stopping after in-flight chunks...",
                flush=True,
            )

        signal.signal(signal.SIGINT, handle_signal)
        signal.signal(signal.SIGTERM, handle_signal)

        stats_lock = threading.Lock()
        worker_factory = lambda wid: Worker(args, index, state, stats_lock)
        round_no = 0
        pending_round = pending_all
        while (
            pending_round
            and not state.stop.is_set()
            and round_no <= args.retry_rounds
        ):
            if round_no > 0:
                print(
                    f"retry round {round_no}: {len(pending_round)} failed chunks after "
                    f"{args.retry_delay:.0f}s delay",
                    flush=True,
                )
                end_wait = time.time() + args.retry_delay
                while time.time() < end_wait and not state.stop.is_set():
                    time.sleep(min(1.0, max(0.0, end_wait - time.time())))
            if not pending_round:
                break
            work_q: queue.Queue = queue.Queue()
            for idx in pending_round:
                work_q.put(idx)
            with state.lock:
                state.failed.clear()
            threads: list[threading.Thread] = []
            for wid in range(args.workers):
                t = threading.Thread(
                    target=worker_main,
                    args=(wid, work_q, worker_factory, state, args),
                    name=f"en-bn-worker-{wid}",
                    daemon=True,
                )
                t.start()
                threads.append(t)
            while any(t.is_alive() for t in threads):
                for t in threads:
                    t.join(timeout=1.0)
                    if not t.is_alive():
                        continue
                    break
                state.write_progress(force=False)
                if state.stop.is_set():
                    break
            for t in threads:
                t.join(timeout=5.0)
            state.write_progress(force=True)
            with state.lock:
                pending_round = sorted(state.failed)
            round_no += 1

        progress = state.write_progress(force=True)
        if stop_flag["interrupted"]:
            print("interrupted; progress saved", flush=True)
            raise SystemExit(130)
        if progress.get("complete"):
            print(
                "COMPLETE: "
                + json.dumps(
                    {
                        "completed_rows": progress["completed_rows"],
                        "completed_chunks": progress["completed_chunks"],
                        "counts": progress["counts"],
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
            return
        print(
            "INCOMPLETE: "
            + json.dumps(
                {
                    "completed_rows": progress["completed_rows"],
                    "pending_rows": progress["pending_rows"],
                    "completed_chunks": progress["completed_chunks"],
                    "total_chunks": progress["total_chunks"],
                    "failed_chunks_count": progress["failed_chunks_count"],
                    "failed_chunks_sample": progress["failed_chunks"][:5],
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
        raise SystemExit(2)
    finally:
        try:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
            lock_fh.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
