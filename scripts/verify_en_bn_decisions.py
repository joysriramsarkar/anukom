#!/usr/bin/env python3
"""Semantic verification through the Gemini Decisions API.

Originally English→Bengali; `--direction` also supports ja-bn, ko-bn and zh-bn
(the rubric and local QA rules are direction-specific, inputs always use
`source`/`target` fields).

Uses `gemini-decision-2` on the Decisions API (`/v1beta/decisions`):
- $0.10 per 1M input tokens; zero output tokens.
- Free tier exists for gemini-decision-2 (docs: 50,000 input tokens/min,
  10,000 requests/day, data used to improve Google products).
- No Batch API / context caching for this endpoint.

Design:
- Shared input holds one detailed V/M/R rubric plus compact `i||EN||BN` lines;
  every pair gets its own `choice` question (`V` / `M` / `R`, empty criteria
  descriptions because labels are defined once in the shared rubric).
- Each request is a batch of rows (default 50, max 1000); chunks of rows
  (default 500) are checkpointed atomically so runs are resumable.
- Local QA runs before API calls (direction-specific: en-bn reuses the
  deterministic pre-filter in `verify_en_bn_gemini.local_qa`, CJK directions
  use script/length/number checks in `make_cjk_local_qa`).
- Optional client-side TPM pacing + 429 Retry-After handling for the free tier.
- Optional hard USD budget cap and `--dry-run` token/cost estimate.
- Calibrated per-row probabilities and confidence are stored with each row.

Note on reliability: Decisions API labels vary somewhat with batch grouping
(observed ~80-90% exact agreement across batch sizes on a 60-row test set), so
use probabilities to threshold / route uncertain rows if stricter quality is
needed. See `data/unified/reports/en_bn_decisions_api_test.json`.
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from verify_en_bn_gemini import (  # noqa: E402
    QUALITIES,
    clean_for_prompt,
    local_qa,
    atomic_write_jsonl,
    append_usage_log,
    count_lines,
)

MODEL = "gemini-decision-2"
API_URL = "https://generativelanguage.googleapis.com/v1beta/decisions"
PROMPT_VERSION = "en-bn-decisions-v1"
DEFAULT_OUT_DIR = ROOT / "data/unified/verification_large/en-bn/decisions"
DEFAULT_PROGRESS = ROOT / "data/unified/reports/en_bn_decisions_progress.json"
DEFAULT_PRICE_PER_M = 0.10

DECISION_RUBRIC = """Evaluate each numbered English→Bengali translation pair independently. Choose exactly one label per pair:
V = very_good: full meaning preserved (all facts, numbers, names, negation, entities, relationships, nuance); fluent, natural Bengali; no errors.
M = medium: core meaning preserved; only minor non-fatal issues such as slightly stiff or literal phrasing, awkward register/style, or a small nuance loss/addition that does not change core facts; still usable.
R = rejected: any substantive problem: mistranslation; changed meaning; wrong, missing, or added fact/number/name/negation; major omission or addition; untranslated or foreign-script text; nonsense; corrupted Bengali (missing letters, missing spaces inside words, garbled spelling, invented words); severe grammar; or wrong language.
Rules: Common English acronyms/loanwords are fine. Minor punctuation differences are not errors by themselves. Political, religious, or historical topics are not errors. Missing SPACES between words or letters forming unreadable/garbled words IS an R error. Judge strictly: when in doubt between M and R, choose R if a normal Bengali reader would find the sentence broken or meaning changed. Each line is: index||English||Bengali."""

DIRECTION_SRC_NAMES = {
    "en-bn": "English",
    "ja-bn": "Japanese",
    "ko-bn": "Korean",
    "zh-bn": "Chinese",
}

CJK_BN_SCRIPT_RE = re.compile(r"[\u0980-\u09ff]")
CJK_SRC_SCRIPT_RE = {
    "ja": re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\u3400-\u4dbf]"),
    "ko": re.compile(r"[\uac00-\ud7af\u1100-\u11ff\u3130-\u318f]"),
    "zh": re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]"),
}
CJK_ANY_SCRIPT_RE = re.compile(
    r"[\u3040-\u30ff\u4e00-\u9fff\u3400-\u4dbf\uac00-\ud7af\u1100-\u11ff\u3130-\u318f]"
)
DECOMPOSED_NUKTA_RE = re.compile("[\u09a1\u09a2\u09af]\u09bc")


def make_rubric(direction: str) -> str:
    if direction == "en-bn":
        return DECISION_RUBRIC
    src_name = DIRECTION_SRC_NAMES[direction]
    return f"""Evaluate each numbered {src_name}→Bengali translation pair independently. Choose exactly one label per pair:
V = very_good: full meaning preserved (all facts, numbers, names, negation, entities, relationships, nuance); fluent, natural Bengali; no errors.
M = medium: core meaning preserved; only minor non-fatal issues such as slightly stiff or literal phrasing, awkward register/style, or a small nuance loss/addition that does not change core facts; still usable.
R = rejected: any substantive problem: mistranslation; changed meaning; wrong, missing, or added fact/number/name/negation; major omission or addition; untranslated text; source-script (kana/kanji/hangul) or other foreign-script text left in the Bengali target; nonsense; corrupted Bengali (missing letters, missing spaces inside words, garbled spelling, invented words); severe grammar; or wrong language.
Rules: Common English acronyms/loanwords and transliterated proper names in Bengali are fine. Minor punctuation differences are not errors by themselves. Political, religious, or historical topics are not errors. Missing SPACES between words or letters forming unreadable/garbled words IS an R error. Judge strictly: when in doubt between M and R, choose R if a normal Bengali reader would find the sentence broken or meaning changed. Each line is: index||{src_name}||Bengali."""


def _digit_tokens(s: str) -> list[str]:
    out: list[str] = []
    for ch in s:
        if ch.isdigit():
            try:
                out.append(str(unicodedata.digit(ch)))
            except (TypeError, ValueError):
                pass
    return out


def make_cjk_local_qa(direction: str):
    src_lang = direction.split("-")[0]
    src_re = CJK_SRC_SCRIPT_RE[src_lang]

    def qa(source: str, target: str) -> tuple[list[str], list[str]]:
        hard: list[str] = []
        flags: list[str] = []
        if len(source) < 2 or len(target) < 2:
            return ["empty_or_too_short"], []
        if source == target:
            hard.append("identical_copy")
        if not src_re.search(source):
            hard.append("missing_source_script")
        stripped = "".join(target.split())
        bn_ratio = (
            len(CJK_BN_SCRIPT_RE.findall(stripped)) / len(stripped)
            if stripped
            else 0.0
        )
        if bn_ratio < 0.35:
            hard.append("low_bengali_script")
        if DECOMPOSED_NUKTA_RE.search(target):
            hard.append("decomposed_nukta_target")
        if CJK_ANY_SCRIPT_RE.search(target):
            flags.append("cjk_script_in_target")
        if re.search(r"[A-Za-z]{2,}", target):
            flags.append("latin_word_target")
        if target.count("\u201c") != target.count("\u201d"):
            flags.append("unbalanced_curly_quotes")
        if '"' in target:
            flags.append("ascii_quote_target")
        if re.search("[\u09e6-\u09ef]", target):
            flags.append("bengali_digits_target")
        if len(target) > 500:
            flags.append("long_target")
        if _digit_tokens(source) != _digit_tokens(target):
            flags.append("number_mismatch")
        return hard, flags

    return qa


def configure_direction(direction: str) -> None:
    global DECISION_RUBRIC, PROMPT_VERSION, local_qa
    if direction == "en-bn":
        return
    DECISION_RUBRIC = make_rubric(direction)
    PROMPT_VERSION = f"{direction}-decisions-v1"
    local_qa = make_cjk_local_qa(direction)


def validation_sample(direction: str) -> dict:
    return {
        "en-bn": {"source": "Hello", "target": "হ্যালো"},
        "ja-bn": {"source": "こんにちは", "target": "হ্যালো"},
        "ko-bn": {"source": "안녕하세요", "target": "হ্যালো"},
        "zh-bn": {"source": "你好", "target": "হ্যালো"},
    }[direction]


LABEL_TO_QUALITY = {"V": "very_good", "M": "medium", "R": "rejected"}
QUALITY_TO_LABEL = {v: k for k, v in LABEL_TO_QUALITY.items()}
VALID_LABELS = set(LABEL_TO_QUALITY)

# Compact legacy verdict index format (see build_en_bn_legacy_index.py):
#   16s hash || <IBH row_index, quality_code, reason_len> || reason utf-8
LEGACY_QUALITY_CODES = {0: "very_good", 1: "medium", 2: "rejected"}
LEGACY_METHOD = "legacy_gemma-4-31b"


def row_hash(row: dict) -> bytes:
    return hashlib.blake2b(
        (
            str(row.get("id", ""))
            + "\x1f"
            + str(row.get("source", ""))
            + "\x1f"
            + str(row.get("target", ""))
        ).encode("utf-8"),
        digest_size=16,
    ).digest()


def load_legacy_index(path: Path | None) -> dict[bytes, dict]:
    """Load the binary hash->legacy verdict index produced by
    `scripts/build_en_bn_legacy_index.py`. Rows matching a hash are copied
    from the legacy Gemma-4-31B verification instead of being sent to the API.
    """
    if not path:
        return {}
    data = Path(path).read_bytes()
    out: dict[bytes, dict] = {}
    pos = 0
    n = len(data)
    while pos < n:
        if pos + 23 > n:
            raise ValueError(f"truncated legacy index at byte {pos}")
        h = data[pos : pos + 16]
        row_index, qcode, reason_len = struct.unpack_from("<IBH", data, pos + 16)
        pos += 23
        reason = data[pos : pos + reason_len].decode("utf-8", errors="replace")
        pos += reason_len
        quality = LEGACY_QUALITY_CODES.get(qcode)
        if quality is None:
            raise ValueError(f"bad legacy quality code {qcode} at byte {pos}")
        out.setdefault(
            h,
            {
                "legacy_row_index": int(row_index),
                "quality": quality,
                "reason": reason,
            },
        )
    return out


def estimate_tokens_batched(rows: list[dict], batch_size: int) -> int:
    total = 0
    for start in range(0, len(rows), batch_size):
        total += estimate_tokens(rows[start : start + batch_size])
    return total

# Token estimator calibrated on real gemini-decision-2 runs:
#   total ≈ 61 * n_rows + 0.234 * sum(len(src)+len(tgt)) + 250 (rubric overhead)
# Checked against 60-row pilot (5588 actual) and 700-row opus-alt batch (86324).
TOKENS_PER_ROW_FIXED = 61.0
TOKENS_PER_CHAR = 0.234
TOKENS_PER_REQUEST_RUBRIC = 250.0


def prompt_sha256() -> str:
    return hashlib.sha256(DECISION_RUBRIC.encode("utf-8")).hexdigest()


def clean_pair_field(s: object) -> str:
    text = clean_for_prompt(s)
    # Prevent the `||` field delimiter from appearing inside text.
    return re.sub(r"\|{2,}", " | ", text)


def pair_chars(row: dict) -> int:
    return len(str(row.get("source", ""))) + len(str(row.get("target", "")))


def estimate_tokens(rows: list[dict]) -> int:
    total_chars = sum(pair_chars(r) for r in rows)
    return int(
        round(
            TOKENS_PER_ROW_FIXED * len(rows)
            + TOKENS_PER_CHAR * total_chars
            + TOKENS_PER_REQUEST_RUBRIC
        )
    )


def build_payload(rows: list[dict]) -> dict:
    lines = "\n".join(
        f"{i}||{clean_pair_field(r.get('source', ''))}||"
        f"{clean_pair_field(r.get('target', ''))}"
        for i, r in enumerate(rows)
    )
    questions = {
        f"p{i}": {
            "type": "choice",
            "instructions": f"Rate pair {i}",
            "criteria": {"V": "", "M": "", "R": ""},
        }
        for i in range(len(rows))
    }
    return {
        "model": MODEL,
        "input": DECISION_RUBRIC + "\n\n" + lines,
        "questions": questions,
    }


def parse_retry_delay(headers: dict | None, error_obj: dict | None, default: float) -> float:
    wait = default
    if headers:
        ra = headers.get("Retry-After") or headers.get("retry-after")
        if ra:
            try:
                wait = max(wait, float(ra))
            except ValueError:
                pass
    if isinstance(error_obj, dict):
        for d in error_obj.get("details", []) or []:
            if isinstance(d, dict) and str(d.get("@type", "")).endswith("RetryInfo"):
                delay = str(d.get("retryDelay", ""))
                m = re.match(r"^(\d+(?:\.\d+)?)s$", delay.strip())
                if m:
                    wait = max(wait, float(m.group(1)))
        msg = str(error_obj.get("message", ""))
        m = re.search(r"retry in (\d+(?:\.\d+)?)s", msg)
        if m:
            wait = max(wait, float(m.group(1)))
    return wait


class TokenRateLimiter:
    """Rolling 60-second token bucket with reservation entries."""

    def __init__(self, tpm: float) -> None:
        self.tpm = float(tpm)
        self.lock = threading.Lock()
        self.entries: collections.deque[list[float]] = collections.deque()

    def acquire(self, est_tokens: float) -> list[float]:
        est = max(1.0, float(est_tokens))
        while True:
            with self.lock:
                now = time.time()
                while self.entries and now - self.entries[0][0] >= 60.0:
                    self.entries.popleft()
                used = sum(e[1] for e in self.entries)
                if used + est <= self.tpm:
                    entry = [now, est]
                    self.entries.append(entry)
                    return entry
                if self.entries:
                    wait = min(5.0, max(0.05, 60.0 - (now - self.entries[0][0]) + 0.05))
                else:
                    wait = 0.5
            time.sleep(wait)

    def settle(self, entry: list[float] | None, actual_tokens: float) -> None:
        if entry is None:
            return
        with self.lock:
            entry[1] = max(0.0, float(actual_tokens))


class DecisionsClient:
    def __init__(
        self,
        api_key: str,
        api_url: str = API_URL,
        timeout: float = 240.0,
        call_attempts: int = 6,
        tpm: float = 0.0,
        label: str = "",
    ) -> None:
        self.api_key = api_key
        self.api_url = api_url
        self.timeout = timeout
        self.call_attempts = call_attempts
        self.limiter = TokenRateLimiter(tpm) if tpm and tpm > 0 else None
        self.label = label or "key"
        self.key_fingerprint = hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:10]

    def evaluate_batch(self, rows: list[dict]) -> tuple[list[dict], dict]:
        payload = build_payload(rows)
        est_tokens = estimate_tokens(rows)
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        last_err = "unknown error"
        for attempt in range(1, self.call_attempts + 1):
            entry = self.limiter.acquire(est_tokens) if self.limiter else None
            t0 = time.time()
            req = urllib.request.Request(
                self.api_url,
                data=body,
                headers={
                    "x-goog-api-key": self.api_key,
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                usage = data.get("usage") or {}
                in_tokens = int(usage.get("total_input_tokens", 0))
                if self.limiter:
                    self.limiter.settle(entry, in_tokens)
                answers = data.get("answers") or {}
                out: list[dict] = []
                for i in range(len(rows)):
                    a = answers.get(f"p{i}")
                    if not isinstance(a, dict):
                        raise RuntimeError(f"missing answer for pair {i}")
                    label = str(a.get("choice", ""))
                    if label not in VALID_LABELS:
                        raise RuntimeError(
                            f"invalid label {label!r} for pair {i}"
                        )
                    probs_raw = a.get("probabilities") or {}
                    probs = {
                        str(k): round(float(v), 6)
                        for k, v in probs_raw.items()
                    }
                    out.append(
                        {
                            "label": label,
                            "quality": LABEL_TO_QUALITY[label],
                            "probabilities": probs,
                            "confidence": round(float(a.get("confidence", 0.0)), 6),
                        }
                    )
                usage_info = {
                    "total_input_tokens": in_tokens,
                    "total_output_tokens": int(usage.get("total_output_tokens", 0)),
                    "total_tokens": int(usage.get("total_tokens", in_tokens)),
                    "elapsed_s": round(time.time() - t0, 3),
                }
                return out, usage_info
            except urllib.error.HTTPError as e:
                raw = e.read().decode("utf-8", errors="replace")
                err_obj = None
                try:
                    err_obj = json.loads(raw).get("error")
                except Exception:
                    err_obj = None
                msg = (
                    str(err_obj.get("message"))
                    if isinstance(err_obj, dict) and err_obj.get("message")
                    else raw[:400]
                )
                last_err = f"HTTP {e.code}: {msg}"
                if self.limiter:
                    self.limiter.settle(entry, 0)
                retryable = e.code in (408, 409, 429, 500, 502, 503, 504)
                if not retryable or attempt >= self.call_attempts:
                    raise RuntimeError(last_err)
                if e.code == 429:
                    wait = parse_retry_delay(e.headers, err_obj, default=5.0)
                else:
                    wait = min(30.0, 2.0 * (2 ** (attempt - 1)))
                wait = min(90.0, wait + 0.5)
                print(
                    f"[retry {attempt}/{self.call_attempts}] {last_err[:160]} "
                    f"(sleep {wait:.1f}s)",
                    flush=True,
                )
                time.sleep(wait)
            except Exception as e:  # network/timeouts/parse
                last_err = f"{type(e).__name__}: {e}"
                if self.limiter:
                    self.limiter.settle(entry, 0)
                if attempt >= self.call_attempts:
                    raise RuntimeError(last_err)
                wait = min(30.0, 1.5 * (2 ** (attempt - 1)))
                print(
                    f"[retry {attempt}/{self.call_attempts}] {last_err[:160]} "
                    f"(sleep {wait:.1f}s)",
                    flush=True,
                )
                time.sleep(wait)
        raise RuntimeError(last_err)


def resolve_api_key(args: argparse.Namespace) -> str:
    if args.api_key_file:
        p = Path(args.api_key_file)
        if p.exists():
            key = p.read_text(encoding="utf-8").strip()
            if key:
                return key
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key
    candidates = [
        args.opencode_cli,
        os.environ.get("OPENCODE_CLI"),
        "/mnt/c/Users/joysr/AppData/Local/Programs/ai.opencode.desktop/opencode-cli.exe",
    ]
    for exe in candidates:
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
                if (
                    c.get("integrationID") == "google"
                    and c.get("label") == args.opencode_key_label
                ):
                    key = str(c.get("value", {}).get("key", "")).strip()
                    if key:
                        return key
        except Exception:
            continue
    raise RuntimeError(
        "API key not found: provide --api-key-file, GEMINI_API_KEY, or "
        f"OpenCode google credential label {args.opencode_key_label!r}"
    )


def load_extra_keys(key_dir: Path | None) -> list[tuple[str, str]]:
    """Read extra API keys from a directory (one key per file).

    Each regular non-hidden file is treated as one key; blank lines and
    leading/trailing whitespace are ignored. Keys are never logged.
    """
    if not key_dir:
        return []
    key_dir = Path(key_dir)
    if not key_dir.exists():
        raise RuntimeError(f"extra keys directory not found: {key_dir}")
    out: list[tuple[str, str]] = []
    for p in sorted(key_dir.iterdir()):
        if not p.is_file() or p.name.startswith("."):
            continue
        try:
            raw = p.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            print(f"[warn] could not read key file {p.name}: {e}", flush=True)
            continue
        key = next((line.strip() for line in raw.splitlines() if line.strip()), "")
        if key:
            out.append((p.stem, key))
    return out


def make_record(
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
        "label": verdict.get("label"),
        "probabilities": verdict.get("probabilities"),
        "confidence": verdict.get("confidence"),
        "method": method,
    }
    if verdict.get("reason"):
        rec["reason"] = verdict["reason"]
    if flags:
        rec["flags"] = flags
    return rec


class CostTracker:
    def __init__(self, price_per_m: float) -> None:
        self.lock = threading.Lock()
        self.price_per_m = price_per_m
        self.api_calls = 0
        self.rows_sent = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.total_tokens = 0
        self.api_elapsed_s = 0.0

    def add(self, usage: dict, rows_sent: int) -> None:
        with self.lock:
            self.api_calls += 1
            self.rows_sent += rows_sent
            self.input_tokens += int(usage.get("total_input_tokens", 0))
            self.output_tokens += int(usage.get("total_output_tokens", 0))
            self.total_tokens += int(usage.get("total_tokens", 0))
            self.api_elapsed_s += float(usage.get("elapsed_s", 0.0))

    def snapshot(self) -> dict:
        with self.lock:
            cost = self.input_tokens * self.price_per_m / 1e6
            return {
                "api_calls": self.api_calls,
                "rows_sent": self.rows_sent,
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "total_tokens": self.total_tokens,
                "api_elapsed_s": round(self.api_elapsed_s, 2),
                "avg_input_tokens_per_row": round(
                    self.input_tokens / max(1, self.rows_sent), 2
                ),
                "cost_usd": round(cost, 6),
                "price_per_m_input_tokens_usd": self.price_per_m,
            }


def process_chunk(
    rows: list[tuple[str, int, dict]],
    client: DecisionsClient,
    args: argparse.Namespace,
    tracker: CostTracker,
    usage_log_path: Path,
    usage_log_lock: threading.Lock,
    legacy_index: dict[bytes, dict] | None = None,
    key_stats: dict[str, dict] | None = None,
    key_stats_lock: threading.Lock | None = None,
) -> list[dict]:
    out_records: list[dict | None] = [None] * len(rows)
    api_positions: list[int] = []
    row_flags: dict[int, list[str]] = {}
    for pos, (input_key, line_idx, row) in enumerate(rows):
        src = str(row.get("source", ""))
        tgt = str(row.get("target", ""))
        if legacy_index:
            legacy = legacy_index.get(row_hash(row))
            if legacy is not None:
                rec = make_record(
                    input_key,
                    line_idx,
                    row,
                    {
                        "quality": legacy["quality"],
                        "label": QUALITY_TO_LABEL[legacy["quality"]],
                        "reason": legacy["reason"],
                        "probabilities": None,
                        "confidence": None,
                    },
                    method=LEGACY_METHOD,
                )
                rec["legacy_row_index"] = legacy["legacy_row_index"]
                out_records[pos] = rec
                continue
        hard, flags = local_qa(src, tgt)
        row_flags[pos] = flags
        if hard:
            out_records[pos] = make_record(
                input_key,
                line_idx,
                row,
                {
                    "quality": "rejected",
                    "label": "R",
                    "reason": "local QA: " + ", ".join(hard),
                    "probabilities": None,
                    "confidence": None,
                },
                method="local_qa",
                flags=flags or None,
            )
        else:
            api_positions.append(pos)

    def run_batch(pos_batch: list[int]) -> None:
        if not pos_batch:
            return
        sub_rows = [
            {
                "source": str(rows[p][2].get("source", "")),
                "target": str(rows[p][2].get("target", "")),
            }
            for p in pos_batch
        ]
        try:
            verdicts, usage = client.evaluate_batch(sub_rows)
        except RuntimeError as e:
            if "Input blocked" in str(e):
                if len(pos_batch) > 1:
                    # Content-safety filter is triggered by at least one row:
                    # bisect until the offending row(s) can be isolated.
                    mid = len(pos_batch) // 2
                    run_batch(pos_batch[:mid])
                    run_batch(pos_batch[mid:])
                    return
                p = pos_batch[0]
                input_key, line_idx, row = rows[p]
                out_records[p] = make_record(
                    input_key,
                    line_idx,
                    row,
                    {
                        "quality": "rejected",
                        "label": "R",
                        "reason": "content_safety_block: Google Decisions API Input blocked",
                        "probabilities": None,
                        "confidence": None,
                    },
                    method="content_safety_block",
                    flags=row_flags.get(p) or None,
                )
                return
            raise
        tracker.add(usage, len(pos_batch))
        if key_stats is not None and key_stats_lock is not None:
            with key_stats_lock:
                ks = key_stats.setdefault(
                    client.label,
                    {
                        "label": client.label,
                        "key_fingerprint": client.key_fingerprint,
                        "api_calls": 0,
                        "rows_sent": 0,
                        "input_tokens": 0,
                        "api_elapsed_s": 0.0,
                        "failed_chunks": 0,
                    },
                )
                ks["api_calls"] += 1
                ks["rows_sent"] += len(pos_batch)
                ks["input_tokens"] += int(usage.get("total_input_tokens", 0))
                ks["api_elapsed_s"] = round(
                    ks["api_elapsed_s"] + float(usage.get("elapsed_s", 0.0)), 2
                )
        append_usage_log(
            usage_log_path,
            usage_log_lock,
            {
                "at": int(time.time()),
                "model": MODEL,
                "run_label": getattr(args, "run_label", ""),
                "key_label": client.label,
                "key_fingerprint": client.key_fingerprint,
                "rows": len(pos_batch),
                "est_tokens": estimate_tokens(sub_rows),
                **usage,
            },
        )
        for p, v in zip(pos_batch, verdicts):
            input_key, line_idx, row = rows[p]
            out_records[p] = make_record(
                input_key,
                line_idx,
                row,
                v,
                method="gemini-decision-2",
                flags=row_flags.get(p) or None,
            )

    for start in range(0, len(api_positions), args.batch_size):
        run_batch(api_positions[start : start + args.batch_size])
    assert all(r is not None for r in out_records)
    return [r for r in out_records if r is not None]


def chunk_path(out_dir: Path, input_key: str, chunk_idx: int) -> Path:
    shard = f"shard_{chunk_idx // 1000:03d}"
    return out_dir / input_key / shard / f"{input_key}_{chunk_idx:05d}.jsonl"


def dry_run(args: argparse.Namespace) -> None:
    input_paths = [Path(p) for p in args.inputs]
    legacy_index = load_legacy_index(Path(args.legacy_index) if args.legacy_index else None)
    total_rows = 0
    total_api_rows = 0
    total_legacy_rows = 0
    total_local_qa_rows = 0
    total_chars = 0
    total_est = 0
    per_input: dict[str, dict] = {}
    for p in input_paths:
        rows = 0
        api_rows = 0
        legacy_rows = 0
        local_qa_rows = 0
        chars = 0
        est = 0
        batch: list[dict] = []

        def flush() -> int:
            nonlocal est
            if not batch:
                return 0
            t = estimate_tokens(batch)
            batch.clear()
            return t

        with p.open(encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                if args.max_rows and total_rows + rows >= args.max_rows:
                    break
                r = json.loads(line)
                rows += 1
                if legacy_index and row_hash(r) in legacy_index:
                    legacy_rows += 1
                    continue
                hard, _ = local_qa(str(r.get("source", "")), str(r.get("target", "")))
                if hard:
                    local_qa_rows += 1
                    continue
                api_rows += 1
                chars += pair_chars(r)
                batch.append(r)
                if len(batch) >= args.batch_size:
                    est += flush()
        est += flush()
        per_input[p.stem] = {
            "rows": rows,
            "legacy_reused_rows": legacy_rows,
            "local_qa_rejected_rows": local_qa_rows,
            "api_rows": api_rows,
            "avg_chars": round(chars / max(1, api_rows), 1),
            "estimated_tokens": est,
            "estimated_cost_usd": round(est * args.price_per_m / 1e6, 4),
        }
        total_rows += rows
        total_api_rows += api_rows
        total_legacy_rows += legacy_rows
        total_local_qa_rows += local_qa_rows
        total_chars += chars
        total_est += est
    out = {
        "dry_run": True,
        "model": MODEL,
        "prompt_version": PROMPT_VERSION,
        "prompt_sha256": prompt_sha256(),
        "batch_size": args.batch_size,
        "legacy_index": str(args.legacy_index) if args.legacy_index else None,
        "rows": total_rows,
        "legacy_reused_rows": total_legacy_rows,
        "local_qa_rejected_rows": total_local_qa_rows,
        "api_rows": total_api_rows,
        "avg_chars": round(total_chars / max(1, total_api_rows), 1),
        "estimated_tokens": total_est,
        "estimated_cost_usd": round(total_est * args.price_per_m / 1e6, 4),
        "price_per_m_input_tokens_usd": args.price_per_m,
        "rows_within_budget": (
            int(args.budget_usd * 1e6 / (args.price_per_m * total_est / max(1, total_api_rows)))
            if args.budget_usd and args.price_per_m and total_api_rows and total_est
            else None
        ),
        "per_input": per_input,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)


def production_main(args: argparse.Namespace) -> None:
    input_paths = [Path(p) for p in args.inputs]
    out_dir = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    base_key = resolve_api_key(args)
    base_label = (
        f"file:{Path(args.api_key_file).stem}"
        if args.api_key_file and Path(args.api_key_file).exists()
        else f"opencode:{args.opencode_key_label}"
    )
    key_entries: list[tuple[str, str]] = [(base_label, base_key)]
    seen_key_hashes = {hashlib.sha256(base_key.encode("utf-8")).hexdigest()}
    extra_entries = load_extra_keys(args.extra_keys_dir)
    for label, key in extra_entries:
        kh = hashlib.sha256(key.encode("utf-8")).hexdigest()
        if kh in seen_key_hashes:
            print(f"[warn] duplicate key skipped: {label}", flush=True)
            continue
        seen_key_hashes.add(kh)
        key_entries.append((f"extra:{label}", key))
    clients: list[DecisionsClient] = []
    used_labels: set[str] = set()
    for label, key in key_entries:
        uniq = label
        n = 2
        while uniq in used_labels:
            uniq = f"{label}#{n}"
            n += 1
        used_labels.add(uniq)
        clients.append(
            DecisionsClient(
                key,
                api_url=args.api_url,
                timeout=args.timeout,
                call_attempts=args.call_attempts,
                tpm=args.tpm,
                label=uniq,
            )
        )
    legacy_index = load_legacy_index(Path(args.legacy_index) if args.legacy_index else None)
    if legacy_index:
        print(f"legacy index loaded: {len(legacy_index):,} hashes", flush=True)
    if args.validate_keys:
        valid_clients: list[DecisionsClient] = []
        for c in clients:
            try:
                c.evaluate_batch([validation_sample(args.direction)])
                print(f"[key ok] {c.label} ({c.key_fingerprint})", flush=True)
                valid_clients.append(c)
            except Exception as e:
                print(
                    f"[key failed] {c.label} ({c.key_fingerprint}): "
                    f"{type(e).__name__}: {str(e)[:200]}",
                    flush=True,
                )
        if not valid_clients:
            raise RuntimeError("key validation failed for all API keys")
        clients = valid_clients
    print(
        "api keys: "
        + ", ".join(f"{c.label} ({c.key_fingerprint})" for c in clients),
        flush=True,
    )
    tracker = CostTracker(args.price_per_m)
    usage_lock = threading.Lock()
    usage_log = out_dir / "api_usage.jsonl"
    progress_path = Path(args.progress) if args.progress else out_dir / "progress.json"
    started = time.time()
    total_rows_est = sum(count_lines(p) for p in input_paths)
    if args.max_rows:
        total_rows_est = min(total_rows_est, args.max_rows)
    print(
        f"inputs: {len(input_paths)} files, {total_rows_est:,} rows; "
        f"chunk_size={args.chunk_size}, batch_size={args.batch_size}, "
        f"workers={args.workers}, tpm={args.tpm}, budget_usd={args.budget_usd}",
        flush=True,
    )

    state_lock = threading.Lock()
    state = {
        "done_chunks": 0,
        "failed_chunks": 0,
        "skipped_chunks": 0,
        "rows_done": 0,
        "counts": collections.Counter(),
        "local_qa_rejects": 0,
        "legacy_reused_rows": 0,
        "failed": [],
        "errors": [],
        "budget_stopped": False,
        "max_rows_stopped": False,
        "reserved_usd": 0.0,
        "key_stats": {
            c.label: {
                "label": c.label,
                "key_fingerprint": c.key_fingerprint,
                "api_calls": 0,
                "rows_sent": 0,
                "input_tokens": 0,
                "api_elapsed_s": 0.0,
                "failed_chunks": 0,
            }
            for c in clients
        },
    }

    def write_progress() -> None:
        with state_lock:
            snap_tracker = tracker.snapshot()
            snap = {
                "model": MODEL,
                "prompt_version": PROMPT_VERSION,
                "prompt_sha256": prompt_sha256(),
                "total_rows": total_rows_est,
                "rows_done": state["rows_done"],
                "pending_rows": max(0, total_rows_est - state["rows_done"]),
                "done_chunks": state["done_chunks"],
                "failed_chunks": state["failed_chunks"],
                "skipped_chunks": state["skipped_chunks"],
                "counts": {q: state["counts"].get(q, 0) for q in QUALITIES},
                "local_qa_rejects": state["local_qa_rejects"],
                "legacy_reused_rows": state["legacy_reused_rows"],
                "run_label": getattr(args, "run_label", ""),
                "legacy_index": str(args.legacy_index) if args.legacy_index else None,
                "workers": args.workers,
                "batch_size": args.batch_size,
                "chunk_size": args.chunk_size,
                "usage": snap_tracker,
                "cost_usd": snap_tracker["cost_usd"],
                "price_per_m_input_tokens_usd": args.price_per_m,
                "budget_usd": args.budget_usd,
                "budget_stopped": state["budget_stopped"],
                "max_rows_stopped": state["max_rows_stopped"],
                "reserved_usd": round(state["reserved_usd"], 6),
                "key_stats": state["key_stats"],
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

    client_pick_lock = threading.Lock()
    client_rr = [0]

    def pick_client() -> DecisionsClient:
        with client_pick_lock:
            c = clients[client_rr[0] % len(clients)]
            client_rr[0] += 1
            return c

    key_stats = state["key_stats"]
    key_stats_lock = threading.Lock()

    def run_chunk(
        input_key: str,
        chunk_idx: int,
        rows: list[tuple[str, int, dict]],
        reserve_usd: float,
    ) -> None:
        try:
            chosen = pick_client()
            records = process_chunk(
                rows,
                chosen,
                args,
                tracker,
                usage_log,
                usage_lock,
                legacy_index,
                key_stats,
                key_stats_lock,
            )
            p = chunk_path(out_dir, input_key, chunk_idx)
            atomic_write_jsonl(p, records)
            with state_lock:
                state["done_chunks"] += 1
                state["rows_done"] += len(rows)
                local_rej = sum(1 for r in records if r["method"] == "local_qa")
                state["local_qa_rejects"] += local_rej
                legacy_reused = sum(1 for r in records if r["method"] == LEGACY_METHOD)
                state["legacy_reused_rows"] += legacy_reused
                for r in records:
                    state["counts"][r["quality"]] += 1
                state["reserved_usd"] = max(0.0, state["reserved_usd"] - reserve_usd)
            if (
                args.progress_interval
                and time.time() - last_progress[0] >= args.progress_interval
            ):
                last_progress[0] = time.time()
                write_progress()
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"[:500]
            with state_lock:
                state["failed_chunks"] += 1
                state["reserved_usd"] = max(0.0, state["reserved_usd"] - reserve_usd)
                state["failed"].append(
                    {
                        "input": input_key,
                        "chunk": chunk_idx,
                        "error": msg,
                        "at": int(time.time()),
                    }
                )
                state["errors"].append(
                    {
                        "input": input_key,
                        "chunk": chunk_idx,
                        "error": msg,
                        "at": int(time.time()),
                    }
                )
            print(f"[FAILED] {input_key} chunk {chunk_idx}: {msg}", flush=True)

    last_progress = [time.time()]
    futures: dict[concurrent.futures.Future, tuple[str, int]] = {}

    def drain_one() -> None:
        done, _ = concurrent.futures.wait(
            list(futures.keys()), return_when=concurrent.futures.FIRST_COMPLETED
        )
        for fut in done:
            futures.pop(fut, None)
            fut.result()

    def wait_for_capacity() -> None:
        while len(futures) >= args.workers * 2:
            drain_one()

    def estimate_chunk_api_tokens(rows: list[tuple[str, int, dict]]) -> int:
        api_rows: list[dict] = []
        for _, _, r in rows:
            if legacy_index and row_hash(r) in legacy_index:
                continue
            hard, _ = local_qa(str(r.get("source", "")), str(r.get("target", "")))
            if hard:
                continue
            api_rows.append(r)
        if not api_rows:
            return 0
        return estimate_tokens_batched(api_rows, args.batch_size)

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        scheduled_rows = 0
        stop_scheduling = False
        for p in input_paths:
            if stop_scheduling:
                break
            input_key = p.stem
            chunk_idx = 0
            chunk_rows: list[tuple[str, int, dict]] = []
            rows_in_chunk = 0
            with p.open(encoding="utf-8") as f:
                line_idx = -1
                for line in f:
                    if not line.strip():
                        continue
                    line_idx += 1
                    if args.max_rows and scheduled_rows >= args.max_rows:
                        state["max_rows_stopped"] = True
                        stop_scheduling = True
                        break
                    chunk_rows.append((input_key, line_idx, json.loads(line)))
                    rows_in_chunk += 1
                    if rows_in_chunk >= args.chunk_size:
                        cidx = chunk_idx
                        cp = chunk_path(out_dir, input_key, cidx)
                        if cp.exists():
                            with state_lock:
                                state["skipped_chunks"] += 1
                        else:
                            est_tokens = estimate_chunk_api_tokens(chunk_rows)
                            est_usd = est_tokens * args.price_per_m / 1e6 * 1.15
                            with state_lock:
                                spent = tracker.snapshot()["cost_usd"]
                                if (
                                    args.budget_usd
                                    and spent
                                    + state["reserved_usd"]
                                    + est_usd
                                    > args.budget_usd
                                ):
                                    state["budget_stopped"] = True
                                    stop_scheduling = True
                                else:
                                    state["reserved_usd"] += est_usd
                            if stop_scheduling:
                                chunk_rows = []
                                break
                            wait_for_capacity()
                            scheduled_rows += len(chunk_rows)
                            fut = pool.submit(
                                run_chunk, input_key, cidx, chunk_rows, est_usd
                            )
                            futures[fut] = (input_key, cidx)
                        chunk_rows = []
                        rows_in_chunk = 0
                        chunk_idx += 1
                if stop_scheduling:
                    break
                if rows_in_chunk:
                    cidx = chunk_idx
                    cp = chunk_path(out_dir, input_key, cidx)
                    if cp.exists():
                        with state_lock:
                            state["skipped_chunks"] += 1
                    else:
                        est_tokens = estimate_chunk_api_tokens(chunk_rows)
                        est_usd = est_tokens * args.price_per_m / 1e6 * 1.15
                        with state_lock:
                            spent = tracker.snapshot()["cost_usd"]
                            if (
                                args.budget_usd
                                and spent
                                + state["reserved_usd"]
                                + est_usd
                                > args.budget_usd
                            ):
                                state["budget_stopped"] = True
                                stop_scheduling = True
                            else:
                                state["reserved_usd"] += est_usd
                        if not stop_scheduling:
                            wait_for_capacity()
                            scheduled_rows += len(chunk_rows)
                            fut = pool.submit(
                                run_chunk, input_key, cidx, chunk_rows, est_usd
                            )
                            futures[fut] = (input_key, cidx)
        # Drain remaining in-flight chunks
        while futures:
            drain_one()
    write_progress()
    with state_lock:
        snap = {
            "rows_done": state["rows_done"],
            "done_chunks": state["done_chunks"],
            "failed_chunks": state["failed_chunks"],
            "counts": {q: state["counts"].get(q, 0) for q in QUALITIES},
            "local_qa_rejects": state["local_qa_rejects"],
            "legacy_reused_rows": state["legacy_reused_rows"],
            "budget_stopped": state["budget_stopped"],
            "max_rows_stopped": state["max_rows_stopped"],
        }
    snap["usage"] = tracker.snapshot()
    print(json.dumps(snap, ensure_ascii=False, indent=2), flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", dest="inputs", action="append", required=True)
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--progress", type=Path, default=None)
    ap.add_argument(
        "--api-key-file",
        default=str(Path.home() / ".config/anukom/gemini.key"),
        help="API key file; pass empty string to skip",
    )
    ap.add_argument("--opencode-cli", default=None)
    ap.add_argument(
        "--opencode-key-label",
        default="Google Gemini",
        help="OpenCode google credential label fallback (e.g. 'Gemini API key' for free tier)",
    )
    ap.add_argument("--api-url", default=API_URL)
    ap.add_argument(
        "--extra-keys-dir",
        type=Path,
        default=None,
        help="Directory of extra free-tier API keys (one key per non-hidden file)",
    )
    ap.add_argument(
        "--validate-keys",
        action="store_true",
        help="Send a 1-row smoke request per key and drop failing keys before the run",
    )
    ap.add_argument("--batch-size", type=int, default=50, help="Questions per request (max 1000)")
    ap.add_argument("--chunk-size", type=int, default=500, help="Rows per checkpoint file")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--tpm", type=float, default=0.0, help="Client-side input tokens/min cap (0=off)")
    ap.add_argument("--timeout", type=float, default=240.0)
    ap.add_argument("--call-attempts", type=int, default=6)
    ap.add_argument("--price-per-m", type=float, default=DEFAULT_PRICE_PER_M)
    ap.add_argument("--budget-usd", type=float, default=0.0, help="Stop scheduling when estimated spend reaches this (0=no cap)")
    ap.add_argument("--max-rows", type=int, default=0, help="Limit rows scheduled from inputs (0=all)")
    ap.add_argument("--progress-interval", type=float, default=30.0)
    ap.add_argument(
        "--legacy-index",
        default=None,
        help="Binary legacy verdict index; matching rows reuse legacy labels without API calls",
    )
    ap.add_argument("--run-label", default="", help="Label stored in usage/progress logs (e.g. paid, free)")
    ap.add_argument(
        "--direction",
        choices=sorted(DIRECTION_SRC_NAMES),
        default="en-bn",
        help="Translation direction/rubric (inputs still use source/target fields)",
    )
    ap.add_argument("--dry-run", action="store_true", help="Estimate tokens/cost without API calls")
    args = ap.parse_args()
    if not (1 <= args.batch_size <= 1000):
        ap.error("--batch-size must be between 1 and 1000")
    if args.direction != "en-bn" and args.legacy_index:
        ap.error("--legacy-index is only supported for --direction en-bn")
    configure_direction(args.direction)
    if args.dry_run:
        dry_run(args)
    else:
        production_main(args)


if __name__ == "__main__":
    main()
