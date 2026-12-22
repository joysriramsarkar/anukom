#!/usr/bin/env python3
"""English→Bengali semantic verification through the paid Gemini REST API.

This is the Gemini counterpart to `run_en_bn_verification.py`. It is designed
for the filtered LaBSE splits (`en_bn_labse_high.jsonl` and
`en_bn_labse_borderline.jsonl`) and supports:

- streaming chunked production runs with atomic per-chunk checkpoints;
- a cheap deterministic pilot mode (`--pilot-per-input 30`) that samples rows
  from each input and records token usage;
- deterministic local QA before any API spend (reuses the project's en-bn
  pre-filter rules and Bengali number normalizer);
- compact text output (`n|V`, `n|M|reason`, `n|R|reason`) to keep output tokens
  and cost low, with parser validation and automatic repair of missing rows;
- retries with exponential backoff for transient Gemini errors.

API key resolution order:
1. `--api-key-file` (default: ~/.config/anukom/gemini.key)
2. `GEMINI_API_KEY` environment variable
3. OpenCode CLI `auth export`, selecting integrationID=google and
   label="Google Gemini" (kept in memory only)

Secrets are never logged.
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import hashlib
import json
import math
import os
import pathlib
import random
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from filter_clean_en_bn import check_reject  # noqa: E402

QUALITIES = ("very_good", "medium", "rejected")
VALID_QUALITIES = set(QUALITIES)
PROMPT_VERSION = "en-bn-gemini-compact-v1"
LABELS_ONLY_PROMPT_VERSION = "en-bn-gemini-labels-v1"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_OUT_DIR = ROOT / "data/unified/verification_large/en-bn/gemini"
DEFAULT_PROGRESS = ROOT / "data/unified/reports/en_bn_gemini_progress.json"
MAX_OUTPUT_CAP = 8192

SYSTEM_INSTRUCTION = """You are a rigorous English→Bengali translation quality evaluator.
Judge EVERY pair individually for semantic equivalence, checking meaning, facts, numbers, names, negation, omissions/additions, nuance, grammar/fluency, and foreign-script/language contamination. Do not batch-guess.

Labels:
V = very_good: full meaning preserved (all facts/numbers/negation/entities/nuance), fluent natural Bengali, no omissions/additions/errors; minor subjective style preference allowed.
M = medium: core meaning mostly preserved but non-fatal issues: literal/stiff/unnatural phrasing, register mismatch, small nuance loss/addition not changing main facts, minor awkwardness, or minor punctuation/format issue; still valid for training.
R = rejected: meaning changed or mistranslated; wrong number/entity/negation; significant omission/addition/hallucination; nonsense/unreadable; wrong language or foreign-script text leaked into a side in a way that corrupts it; severe grammar; repetition/duplication; fundamentally wrong translation.

Notes:
- Common established acronyms/product names/loanwords (DNA, AI, GPS, EU, Wi-Fi, WhatsApp, Facebook, YouTube, etc.) are NOT errors.
- If Bengali contains unexplained English/foreign text replacing Bengali words, or source contains random wrong-language text, reject.
- Pure transliteration of a proper name into Bengali is fine; content-changing number/name/negation errors are rejected.
- Political, religious, historical, or sensitive topics are not reasons to reject; only translation quality matters.

Input rows are numbered [n] with EN and BN lines. Output ONLY one line per input row in exact order, no markdown/code fences/extra text:
n|V
n|M|short specific reason
n|R|short specific reason
Reasons max 20 words, no pipe or tab characters. Every n must appear exactly once in order.
"""

LABELS_ONLY_SYSTEM_INSTRUCTION = """You are a rigorous English→Bengali translation quality evaluator.
Judge EVERY pair individually for semantic equivalence: meaning, facts, numbers, names, negation, omissions/additions, nuance, fluency, and foreign-script contamination. Do not batch-guess.

Labels:
V = very_good: full meaning preserved (facts/numbers/negation/entities/nuance), fluent natural Bengali, no errors.
M = medium: core meaning preserved; minor non-fatal issue (stiff/literal phrasing, register/style mismatch, small nuance loss/addition, minor punctuation); still usable.
R = rejected: meaning changed/mistranslated; wrong number/entity/negation; significant omission/addition/hallucination; nonsense/unreadable; wrong language or foreign-script leakage; severe grammar.
Common acronyms/loanwords are fine. Political, religious, historical, or sensitive topics are not grounds for rejection.

Input rows are numbered [n] with EN and BN lines. Output ONLY one line per row: n|V or n|M or n|R.
No markdown, no explanations, no extra text. Every n must appear exactly once in order.
"""


def active_instruction(args: argparse.Namespace) -> str:
    return LABELS_ONLY_SYSTEM_INSTRUCTION if getattr(args, "labels_only", False) else SYSTEM_INSTRUCTION


def active_prompt_version(args: argparse.Namespace) -> str:
    return LABELS_ONLY_PROMPT_VERSION if getattr(args, "labels_only", False) else PROMPT_VERSION


def prompt_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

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
QUOTE_OPEN = "\u201c"
QUOTE_CLOSE = "\u201d"
ASSAMESE_CHARS = "\u09f0\u09f1"


def clean_for_prompt(s: object) -> str:
    if s is None:
        return ""
    text = str(s).replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return _CONTROL_RE.sub(" ", text)


def truncate_words(text: str, limit: int = 30) -> str:
    return " ".join(text.split()[:limit])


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
        quality = _LABEL_TO_QUALITY[m.group(2).upper()]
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
            n = int(obj.get("n", obj.get("id")))
        except Exception:
            return None
        qraw = str(obj.get("quality", obj.get("rating", ""))).strip().lower()
        if qraw in ("good",):
            qraw = "very_good"
        elif qraw in ("bad",):
            qraw = "rejected"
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
    # Tolerate a fenced block or stray prose around the expected lines.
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
    # Also tolerate a single JSON array response.
    if not out:
        stripped = text.strip()
        if stripped.startswith("["):
            try:
                arr = json.loads(stripped)
            except Exception:
                arr = None
            if isinstance(arr, list):
                for obj in arr:
                    if not isinstance(obj, dict):
                        continue
                    try:
                        n = int(obj.get("n", obj.get("row", obj.get("id"))))
                    except Exception:
                        continue
                    if n not in allowed_ns or n in out:
                        continue
                    parsed = parse_labels_line(json.dumps(obj, ensure_ascii=False))
                    if parsed is not None:
                        out[n] = parsed
    return out


def build_prompt(labeled_rows: list[tuple[int, str, str]]) -> str:
    body = "\n".join(
        f"[{n}] EN: {clean_for_prompt(src)}\nBN: {clean_for_prompt(tgt)}"
        for n, src, tgt in labeled_rows
    )
    return "INPUT:\n" + body


def local_qa(source: str, target: str) -> tuple[list[str], list[str]]:
    """Return (hard_reasons, soft_flags) for an en→bn pair.

    Hard reasons reuse the deterministic en-bn pre-filter, except
    `number_mismatch`: the deterministic number checker does not scan English
    number words (e.g. "two" vs "দুই"), so it produces false rejects on valid
    filtered rows. We record it as a soft flag and let the semantic judge decide.
    Soft flags are recorded for inspection but never used to reject by themselves.
    """
    raw_hard = list(check_reject(source, target))
    hard = [r for r in raw_hard if r != "number_mismatch"]
    flags: list[str] = []
    if "number_mismatch" in raw_hard:
        flags.append("number_mismatch")
    if target.count(QUOTE_OPEN) != target.count(QUOTE_CLOSE):
        flags.append("unbalanced_curly_quotes")
    if '"' in target:
        flags.append("ascii_quote_target")
    if re.search(r"[\u09e6-\u09ef]", target):
        flags.append("bengali_digits_target")
    if any(ch in target for ch in ASSAMESE_CHARS):
        flags.append("assamese_char_target")
    if "\n" in target or "\r" in target:
        flags.append("newline_target")
    return hard, flags


def resolve_api_key(api_key_file: Path, opencode_cli: str | None = None) -> str:
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key
    if api_key_file.exists():
        key = api_key_file.read_text(encoding="utf-8").strip()
        if key:
            return key
    exe_candidates = [
        opencode_cli,
        os.environ.get("OPENCODE_CLI"),
        "/mnt/c/Users/joysr/AppData/Local/Programs/ai.opencode.desktop/opencode-cli.exe",
        shutil_which("opencode"),
    ]
    for exe in exe_candidates:
        if not exe or not Path(exe).exists():
            continue
        try:
            out = subprocess.run(
                [exe, "auth", "export"], capture_output=True, text=True, timeout=60
            )
            if out.returncode != 0:
                continue
            creds = json.loads(out.stdout)
            for c in creds:
                if c.get("integrationID") == "google" and c.get("label") == "Google Gemini":
                    key = str(c.get("value", {}).get("key", "")).strip()
                    if key:
                        return key
        except Exception:
            continue
    raise RuntimeError(
        "Gemini API key not found: set GEMINI_API_KEY or write "
        f"{api_key_file} (chmod 600)"
    )


def shutil_which(cmd: str) -> str | None:
    import shutil

    return shutil.which(cmd)


class GeminiApiClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        timeout: float = 120.0,
        call_attempts: int = 5,
        rpm: float = 0.0,
        api_url: str = DEFAULT_API_URL,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.call_attempts = call_attempts
        self.api_url = api_url.format(model=model)
        self._rate_interval = (60.0 / rpm) if rpm and rpm > 0 else 0.0
        self._rate_lock = threading.Lock()
        self._next_allowed = 0.0

    def _pace(self) -> None:
        if self._rate_interval <= 0:
            return
        with self._rate_lock:
            now = time.time()
            wait = max(0.0, self._next_allowed - now)
            self._next_allowed = max(now, self._next_allowed) + self._rate_interval
        if wait > 0:
            time.sleep(wait)

    def _scrub(self, text: str) -> str:
        return text.replace(self.api_key, "<redacted>") if self.api_key else text

    def _call_once(
        self, prompt: str, max_output_tokens: int, system_instruction: str
    ) -> dict:
        payload = {
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.0,
                "maxOutputTokens": max_output_tokens,
            },
        }
        req = urllib.request.Request(
            self.api_url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "x-goog-api-key": self.api_key,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        elapsed = time.time() - t0
        candidates = body.get("candidates") or []
        if not candidates:
            feedback = body.get("promptFeedback") or {}
            raise GeminiBlockedError(
                f"no candidates (blockReason={feedback.get('blockReason')})"
            )
        cand = candidates[0]
        parts = cand.get("content", {}).get("parts", []) or []
        text = "".join(
            str(p.get("text", "")) for p in parts if not p.get("thought")
        )
        finish = cand.get("finishReason")
        usage = body.get("usageMetadata") or {}
        return {
            "text": text,
            "finish": finish,
            "usage": {
                "prompt_tokens": int(usage.get("promptTokenCount", 0) or 0),
                "candidates_tokens": int(usage.get("candidatesTokenCount", 0) or 0),
                "thoughts_tokens": int(usage.get("thoughtsTokenCount", 0) or 0),
                "total_tokens": int(usage.get("totalTokenCount", 0) or 0),
            },
            "model_version": body.get("modelVersion"),
            "service_tier": usage.get("serviceTier"),
            "elapsed_s": round(elapsed, 3),
        }

    def call(
        self, prompt: str, max_output_tokens: int, system_instruction: str
    ) -> dict:
        last_err: Exception | None = None
        for attempt in range(self.call_attempts):
            self._pace()
            try:
                return self._call_once(prompt, max_output_tokens, system_instruction)
            except urllib.error.HTTPError as e:
                try:
                    raw = e.read().decode("utf-8", errors="replace")
                except Exception:
                    raw = ""
                safe = self._scrub(raw)[:500]
                last_err = RuntimeError(f"HTTP {e.code}: {safe}")
                retry_after = 0.0
                try:
                    retry_after = float(e.headers.get("Retry-After") or 0)
                except Exception:
                    retry_after = 0.0
                if e.code in (400, 401, 403, 404):
                    # Authentication/model/request errors are not transient.
                    if e.code == 429:
                        pass
                    else:
                        if attempt >= self.call_attempts - 1:
                            raise last_err
                        time.sleep(min(20.0, retry_after or 2.0))
                        continue
                elif e.code == 429:
                    delay = min(90.0, retry_after or (2.0 ** attempt) * 4.0)
                    if attempt < self.call_attempts - 1:
                        time.sleep(delay + random.uniform(0, 1.5))
                        continue
                elif e.code in (408, 500, 502, 503, 504):
                    pass
                elif attempt >= self.call_attempts - 1:
                    raise last_err
            except GeminiBlockedError as e:
                last_err = e
                if attempt >= self.call_attempts - 1:
                    raise
                time.sleep(2.0 + random.uniform(0, 1.0))
                continue
            except Exception as e:  # timeout, connection reset, malformed JSON
                last_err = RuntimeError(f"{type(e).__name__}: {self._scrub(str(e))[:300]}")
            if attempt < self.call_attempts - 1:
                delay = min(90.0, (2.0 ** attempt) * 3.0) + random.uniform(0, 1.5)
                time.sleep(delay)
        assert last_err is not None
        raise last_err


class GeminiBlockedError(RuntimeError):
    pass


class UsageAccumulator:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.calls = 0
        self.rows = 0
        self.prompt_tokens = 0
        self.candidates_tokens = 0
        self.thoughts_tokens = 0
        self.total_tokens = 0
        self.elapsed_s = 0.0
        self.api_model_versions: collections.Counter = collections.Counter()
        self.service_tiers: collections.Counter = collections.Counter()

    def add(self, usage: dict, nrows: int) -> None:
        with self.lock:
            self.calls += 1
            self.rows += nrows
            self.prompt_tokens += int(usage.get("prompt_tokens", 0))
            self.candidates_tokens += int(usage.get("candidates_tokens", 0))
            self.thoughts_tokens += int(usage.get("thoughts_tokens", 0))
            self.total_tokens += int(usage.get("total_tokens", 0))
            self.elapsed_s += float(usage.get("elapsed_s", 0.0))

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "api_calls": self.calls,
                "rows_sent": self.rows,
                "prompt_tokens": self.prompt_tokens,
                "candidates_tokens": self.candidates_tokens,
                "thoughts_tokens": self.thoughts_tokens,
                "total_tokens": self.total_tokens,
                "api_elapsed_s": round(self.elapsed_s, 2),
                "avg_prompt_tokens_per_row": round(
                    self.prompt_tokens / max(1, self.rows), 2
                ),
                "avg_output_tokens_per_row": round(
                    (self.candidates_tokens + self.thoughts_tokens) / max(1, self.rows), 2
                ),
                "api_model_versions": dict(self.api_model_versions),
                "service_tiers": dict(self.service_tiers),
            }


def evaluate_batch(
    client: GeminiApiClient,
    batch: list[dict],
    usage_acc: UsageAccumulator,
    args: argparse.Namespace,
    usage_log_path: Path | None = None,
    usage_log_lock: threading.Lock | None = None,
) -> list[dict]:
    """Evaluate a batch of rows, repairing missing verdicts in follow-up calls."""
    n = len(batch)
    verdicts: dict[int, dict] = {}
    pending = list(range(n))
    max_out = args.max_output_tokens or min(
        MAX_OUTPUT_CAP, max(1024, n * 40 + 256)
    )
    for rnd in range(args.repair_rounds):
        if not pending:
            break
        labeled = [
            (k, batch[idx]["source"], batch[idx]["target"])
            for k, idx in enumerate(pending)
        ]
        prompt = build_prompt(labeled)
        resp = client.call(prompt, max_out, active_instruction(args))
        call_usage = dict(resp["usage"])
        call_usage["elapsed_s"] = resp.get("elapsed_s", 0.0)
        usage_acc.add(call_usage, len(pending))
        if usage_log_path is not None and usage_log_lock is not None:
            append_usage_log(
                usage_log_path,
                usage_log_lock,
                {
                    "at": int(time.time()),
                    "model": args.model,
                    "rows": len(pending),
                    "round": rnd,
                    "finish": resp.get("finish"),
                    "model_version": resp.get("model_version"),
                    "service_tier": resp.get("service_tier"),
                    **call_usage,
                },
            )
        if resp.get("model_version"):
            usage_acc.api_model_versions[resp["model_version"]] += 1
        if resp.get("service_tier"):
            usage_acc.service_tiers[resp["service_tier"]] += 1
        parsed = parse_verdict_text(resp["text"], set(range(len(pending))))
        for k, v in parsed.items():
            if args.labels_only:
                v["reason"] = "ok" if v["quality"] == "very_good" else ""
                v["issues"] = []
            verdicts[pending[k]] = v
        pending = [idx for idx in range(n) if idx not in verdicts]
        if pending and resp.get("finish") == "MAX_TOKENS":
            max_out = min(MAX_OUTPUT_CAP, max_out * 2)
        if pending and rnd < args.repair_rounds - 1:
            time.sleep(min(15.0, 1.0 * (rnd + 1)) + random.uniform(0, 0.5))
    if pending:
        raise RuntimeError(
            f"missing {len(pending)}/{n} verdicts after {args.repair_rounds} rounds "
            f"(indices {pending[:5]})"
        )
    return [verdicts[i] for i in range(n)]


def make_verdict_record(
    input_key: str,
    line_idx: int,
    row: dict,
    verdict: dict,
    method: str,
    flags: list[str] | None = None,
) -> dict:
    rec = {
        "key": f"{input_key}:{line_idx}",
        "input_key": input_key,
        "line_index": line_idx,
        "id": row.get("id"),
        "quality": verdict["quality"],
        "reason": verdict.get("reason", "ok"),
        "issues": verdict.get("issues", []),
        "method": method,
    }
    if flags:
        rec["flags"] = flags
    return rec


def process_chunk(
    rows: list[tuple[str, int, dict]],
    client: GeminiApiClient,
    usage_acc: UsageAccumulator,
    args: argparse.Namespace,
    usage_log_path: Path,
    usage_log_lock: threading.Lock,
) -> list[dict]:
    out_records: list[dict | None] = [None] * len(rows)
    api_positions: list[int] = []
    row_flags: dict[int, list[str]] = {}
    for pos, (input_key, line_idx, row) in enumerate(rows):
        src = str(row.get("source", ""))
        tgt = str(row.get("target", ""))
        hard, flags = local_qa(src, tgt)
        row_flags[pos] = flags
        if hard:
            out_records[pos] = make_verdict_record(
                input_key,
                line_idx,
                row,
                {
                    "quality": "rejected",
                    "reason": "local QA: " + ", ".join(hard),
                    "issues": [f"local_qa:{h}" for h in hard],
                },
                method="local_qa",
                flags=flags or None,
            )
        else:
            api_positions.append(pos)

    for start in range(0, len(api_positions), args.batch_size):
        pos_batch = api_positions[start : start + args.batch_size]
        sub_rows = [
            {
                "source": str(rows[p][2].get("source", "")),
                "target": str(rows[p][2].get("target", "")),
            }
            for p in pos_batch
        ]
        verdicts = evaluate_batch(
            client, sub_rows, usage_acc, args, usage_log_path, usage_log_lock
        )
        for p, v in zip(pos_batch, verdicts):
            input_key, line_idx, row = rows[p]
            out_records[p] = make_verdict_record(
                input_key,
                line_idx,
                row,
                v,
                method="gemini",
                flags=row_flags.get(p) or None,
            )
    assert all(r is not None for r in out_records)
    return [r for r in out_records if r is not None]


def chunk_path(out_dir: Path, input_key: str, chunk_idx: int) -> Path:
    shard = f"shard_{chunk_idx // 1000:03d}"
    return out_dir / input_key / shard / f"{input_key}_{chunk_idx:05d}.jsonl"


def atomic_write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}.{threading.get_ident()}")
    with tmp.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def append_usage_log(path: Path, lock: threading.Lock, entry: dict) -> None:
    with lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def count_lines(path: Path) -> int:
    n = 0
    with path.open("rb") as f:
        for line in f:
            if line.strip():
                n += 1
    return n


def sample_input_rows(
    input_paths: list[Path], per_input: int, seed: int
) -> tuple[list[tuple[str, int, dict]], dict[str, int]]:
    rng = random.Random(seed)
    sampled: list[tuple[str, int, dict]] = []
    totals: dict[str, int] = {}
    for p in input_paths:
        key = p.stem
        total = count_lines(p)
        totals[key] = total
        k = min(per_input, total)
        chosen = sorted(rng.sample(range(total), k))
        chosen_set = set(chosen)
        with p.open(encoding="utf-8") as f:
            raw_idx = -1
            for line in f:
                if not line.strip():
                    continue
                raw_idx += 1
                if raw_idx in chosen_set:
                    sampled.append((key, raw_idx, json.loads(line)))
                if raw_idx >= chosen[-1]:
                    break
        print(f"sampled {k} rows from {p.name} (total {total:,})", flush=True)
    return sampled, totals


def pilot_main(args: argparse.Namespace) -> None:
    input_paths = [Path(p) for p in args.inputs]
    rows, input_totals = sample_input_rows(
        input_paths, args.pilot_per_input, args.seed
    )
    out_dir = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    api_key = resolve_api_key(Path(args.api_key_file), args.opencode_cli)
    client = GeminiApiClient(
        api_key,
        args.model,
        timeout=args.timeout,
        call_attempts=args.call_attempts,
        rpm=args.rpm,
        api_url=args.api_url,
    )
    usage = UsageAccumulator()
    usage_lock = threading.Lock()
    usage_log = out_dir / "api_usage.jsonl"
    t0 = time.time()
    results: list[dict] = []
    local_rejects = 0
    local_flags = collections.Counter()

    # Prepare batches of 30; evaluate with a small pool for realistic timing.
    api_rows: list[tuple[str, int, dict]] = []
    verdict_by_key: dict[tuple[str, int], dict] = {}
    flags_by_key: dict[tuple[str, int], list[str]] = {}
    for input_key, line_idx, row in rows:
        src, tgt = str(row.get("source", "")), str(row.get("target", ""))
        hard, flags = local_qa(src, tgt)
        flags_by_key[(input_key, line_idx)] = flags
        for fl in flags:
            local_flags[fl] += 1
        if hard:
            local_rejects += 1
            verdict_by_key[(input_key, line_idx)] = make_verdict_record(
                input_key,
                line_idx,
                row,
                {
                    "quality": "rejected",
                    "reason": "local QA: " + ", ".join(hard),
                    "issues": [f"local_qa:{h}" for h in hard],
                },
                method="local_qa",
                flags=flags or None,
            )
        else:
            api_rows.append((input_key, line_idx, row))
    # Preserve deterministic order, batches of args.batch_size.
    for start in range(0, len(api_rows), args.batch_size):
        batch = api_rows[start : start + args.batch_size]
        sub_rows = [
            {
                "source": str(r.get("source", "")),
                "target": str(r.get("target", "")),
            }
            for _, _, r in batch
        ]
        verdicts = evaluate_batch(
            client, sub_rows, usage, args, usage_log, usage_lock
        )
        for (input_key, line_idx, row), v in zip(batch, verdicts):
            verdict_by_key[(input_key, line_idx)] = make_verdict_record(
                input_key,
                line_idx,
                row,
                v,
                method="gemini",
                flags=flags_by_key.get((input_key, line_idx)) or None,
            )
    for input_key, line_idx, row in rows:
        rec = dict(verdict_by_key[(input_key, line_idx)])
        rec["source"] = row.get("source")
        rec["target"] = row.get("target")
        for k in ("labse_score", "corpus", "domain", "provenance", "license_tier"):
            if k in row:
                rec[k] = row[k]
        results.append(rec)
    res_path = out_dir / "pilot_results.jsonl"
    with res_path.open("w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    elapsed = round(time.time() - t0, 2)
    counts = collections.Counter(r["quality"] for r in results)
    per_input = collections.defaultdict(collections.Counter)
    for r in results:
        per_input[r["input_key"]][r["quality"]] += 1
    usage_snap = usage.snapshot()
    total_input_rows = sum(input_totals.values())
    avg_prompt = usage_snap["prompt_tokens"] / max(1, usage_snap["rows_sent"])
    avg_output = (
        usage_snap["candidates_tokens"] + usage_snap["thoughts_tokens"]
    ) / max(1, usage_snap["rows_sent"])
    full_prompt = avg_prompt * total_input_rows
    full_output = avg_output * total_input_rows
    pilot_cost = round(
        usage_snap["prompt_tokens"] * args.price_input_per_m / 1e6
        + (
            usage_snap["candidates_tokens"] + usage_snap["thoughts_tokens"]
        )
        * args.price_output_per_m
        / 1e6,
        6,
    )
    est_full_cost = round(
        full_prompt * args.price_input_per_m / 1e6
        + full_output * args.price_output_per_m / 1e6,
        2,
    )
    instruction = active_instruction(args)
    report = {
        "model": args.model,
        "labels_only": bool(args.labels_only),
        "prompt_version": active_prompt_version(args),
        "prompt_sha256": prompt_sha256(instruction),
        "seed": args.seed,
        "batch_size": args.batch_size,
        "rows": len(results),
        "local_qa_rejects": local_rejects,
        "soft_flags": dict(local_flags),
        "counts": {q: counts.get(q, 0) for q in QUALITIES},
        "percent": {
            q: round(counts.get(q, 0) / max(1, len(results)) * 100, 1)
            for q in QUALITIES
        },
        "per_input": {
            k: {q: c.get(q, 0) for q in QUALITIES} for k, c in per_input.items()
        },
        "input_totals": input_totals,
        "usage": usage_snap,
        "usage_totals": {
            "prompt_tokens": usage_snap["prompt_tokens"],
            "output_tokens": usage_snap["candidates_tokens"]
            + usage_snap["thoughts_tokens"],
            "total_tokens": usage_snap["total_tokens"],
        },
        "pricing_usd_per_million": {
            "input": args.price_input_per_m,
            "output": args.price_output_per_m,
            "source": "Google Gemini Developer API list price, standard tier (Dec 2026)",
        },
        "pilot_cost_usd": pilot_cost,
        "estimated_full_cost_usd": est_full_cost,
        "estimated_full_cost_batch50_usd": round(est_full_cost * 0.5, 2),
        "estimated_full_prompt_tokens": round(full_prompt),
        "estimated_full_output_tokens": round(full_output),
        "elapsed_s": elapsed,
        "avg_seconds_per_call": round(
            usage_snap["api_elapsed_s"] / max(1, usage_snap["api_calls"]), 3
        ),
        "results_file": str(res_path),
        "generated_at_epoch": int(time.time()),
    }
    report_path = out_dir / "pilot_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


def production_main(args: argparse.Namespace) -> None:
    input_paths = [Path(p) for p in args.inputs]
    out_dir = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    api_key = resolve_api_key(Path(args.api_key_file), args.opencode_cli)
    client = GeminiApiClient(
        api_key,
        args.model,
        timeout=args.timeout,
        call_attempts=args.call_attempts,
        rpm=args.rpm,
        api_url=args.api_url,
    )
    usage = UsageAccumulator()
    usage_lock = threading.Lock()
    usage_log = out_dir / "api_usage.jsonl"
    progress_path = Path(args.progress) if args.progress else out_dir / "progress.json"
    started = time.time()
    total_rows_est = sum(count_lines(p) for p in input_paths)
    print(
        f"inputs: {len(input_paths)} files, {total_rows_est:,} rows; "
        f"chunk_size={args.chunk_size}, batch_size={args.batch_size}, workers={args.workers}",
        flush=True,
    )

    state_lock = threading.Lock()
    state = {
        "done_chunks": 0,
        "failed_chunks": 0,
        "rows_done": 0,
        "counts": collections.Counter(),
        "local_qa_rejects": 0,
        "failed": [],
        "errors": [],
    }
    stop = threading.Event()

    def write_progress() -> None:
        with state_lock:
            snap = {
                "model": args.model,
                "labels_only": bool(args.labels_only),
                "prompt_version": active_prompt_version(args),
                "prompt_sha256": prompt_sha256(active_instruction(args)),
                "total_rows": total_rows_est,
                "rows_done": state["rows_done"],
                "pending_rows": max(0, total_rows_est - state["rows_done"]),
                "done_chunks": state["done_chunks"],
                "failed_chunks": state["failed_chunks"],
                "counts": {q: state["counts"].get(q, 0) for q in QUALITIES},
                "local_qa_rejects": state["local_qa_rejects"],
                "workers": args.workers,
                "batch_size": args.batch_size,
                "chunk_size": args.chunk_size,
                "usage": usage.snapshot(),
                "failed_chunk_details": state["failed"][-20:],
                "recent_errors": state["errors"][-20:],
                "elapsed_s": round(time.time() - started, 1),
                "updated_at_epoch": int(time.time()),
            }
        progress_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = progress_path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(snap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        os.replace(tmp, progress_path)

    def run_chunk(
        input_key: str, chunk_idx: int, rows: list[tuple[str, int, dict]]
    ) -> None:
        try:
            records = process_chunk(
                rows, client, usage, args, usage_log, usage_lock
            )
            p = chunk_path(out_dir, input_key, chunk_idx)
            atomic_write_jsonl(p, records)
            with state_lock:
                state["done_chunks"] += 1
                state["rows_done"] += len(rows)
                local_rej = sum(1 for r in records if r["method"] == "local_qa")
                state["local_qa_rejects"] += local_rej
                state["counts"]["rejected"] += sum(
                    1 for r in records if r["method"] == "local_qa"
                )
                for r in records:
                    if r["method"] == "gemini":
                        state["counts"][r["quality"]] += 1
            if args.progress_interval and time.time() - last_progress[0] >= args.progress_interval:
                last_progress[0] = time.time()
                write_progress()
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"[:500]
            with state_lock:
                state["failed_chunks"] += 1
                state["failed"].append(
                    {"input": input_key, "chunk": chunk_idx, "error": msg, "at": int(time.time())}
                )
                state["errors"].append(
                    {"input": input_key, "chunk": chunk_idx, "error": msg, "at": int(time.time())}
                )
            print(f"[FAILED] {input_key} chunk {chunk_idx}: {msg}", flush=True)

    last_progress = [time.time()]
    skipped_chunks = 0

    def wait_for_capacity(futures: dict) -> None:
        while len(futures) >= args.workers * 2 and not stop.is_set():
            done, _ = concurrent.futures.wait(
                futures, return_when=concurrent.futures.FIRST_COMPLETED
            )
            for fut in done:
                futures.pop(fut, None)
                fut.result()

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures: dict[concurrent.futures.Future, tuple[str, int]] = {}
        for p in input_paths:
            input_key = p.stem
            chunk_idx = 0
            chunk_rows: list[tuple[str, int, dict]] = []
            chunk_exists = chunk_path(out_dir, input_key, chunk_idx).exists()
            rows_in_chunk = 0
            with p.open(encoding="utf-8") as f:
                line_idx = -1
                for line in f:
                    if not line.strip():
                        continue
                    line_idx += 1
                    if not chunk_exists:
                        chunk_rows.append((input_key, line_idx, json.loads(line)))
                    rows_in_chunk += 1
                    if rows_in_chunk >= args.chunk_size:
                        if chunk_exists:
                            skipped_chunks += 1
                        else:
                            wait_for_capacity(futures)
                            fut = pool.submit(
                                run_chunk, input_key, chunk_idx, chunk_rows
                            )
                            futures[fut] = (input_key, chunk_idx)
                        chunk_rows = []
                        rows_in_chunk = 0
                        chunk_idx += 1
                        chunk_exists = chunk_path(
                            out_dir, input_key, chunk_idx
                        ).exists()
                # last partial chunk
                if rows_in_chunk:
                    if chunk_exists:
                        skipped_chunks += 1
                    else:
                        wait_for_capacity(futures)
                        fut = pool.submit(
                            run_chunk, input_key, chunk_idx, chunk_rows
                        )
                        futures[fut] = (input_key, chunk_idx)
            print(
                f"queued all chunks for {p.name} (skipped {skipped_chunks} existing)",
                flush=True,
            )
        for fut in concurrent.futures.as_completed(list(futures)):
            try:
                fut.result()
            except Exception as e:
                print(f"[FUTURE ERROR] {e}", flush=True)
        write_progress()
    print(json.dumps(usage.snapshot(), ensure_ascii=False, indent=2), flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--input",
        dest="inputs",
        action="append",
        required=True,
        help="Input JSONL file; repeat for multiple inputs",
    )
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--progress", type=Path, default=None)
    ap.add_argument("--api-key-file", type=Path, default=Path.home() / ".config/anukom/gemini.key")
    ap.add_argument("--opencode-cli", default=None)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--api-url", default=DEFAULT_API_URL)
    ap.add_argument("--batch-size", type=int, default=30)
    ap.add_argument("--chunk-size", type=int, default=300)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--rpm", type=float, default=0.0, help="Optional global requests-per-minute cap")
    ap.add_argument("--timeout", type=float, default=120.0)
    ap.add_argument("--call-attempts", type=int, default=5)
    ap.add_argument("--repair-rounds", type=int, default=3)
    ap.add_argument("--labels-only", action="store_true", help="Ask for only n|V/n|M/n|R, no reasons")
    ap.add_argument("--max-output-tokens", type=int, default=0, help="0 = auto per batch")
    ap.add_argument("--price-input-per-m", type=float, default=0.30)
    ap.add_argument("--price-output-per-m", type=float, default=2.50)
    ap.add_argument("--progress-interval", type=float, default=30.0)
    ap.add_argument("--pilot-per-input", type=int, default=0, help="Sample N rows per input (pilot mode)")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    if args.pilot_per_input > 0:
        pilot_main(args)
    else:
        production_main(args)


if __name__ == "__main__":
    main()
