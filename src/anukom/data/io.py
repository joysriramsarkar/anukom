"""Small I/O helpers for JSONL/Parquet datasets."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Iterator

import orjson


def iter_jsonl(path: str | Path) -> Iterator[dict]:
    with open(path, "rb") as f:
        for line in f:
            line = line.strip()
            if line:
                yield orjson.loads(line)


def write_jsonl(path: str | Path, rows: Iterable[dict]) -> int:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("wb") as f:
        for row in rows:
            f.write(orjson.dumps(row, option=orjson.OPT_APPEND_NEWLINE))
            n += 1
    return n


def write_parquet(path: str | Path, rows: Iterable[dict]) -> int:
    import pandas as pd

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(list(rows))
    df.to_parquet(path, index=False)
    return len(df)
