#!/usr/bin/env python3
"""Normalize Bengali nukta letters inside Parquet dataset files.

Rewrites string-typed columns (including dictionary-encoded, struct, list
and map columns) replacing decomposed base+NUKTA sequences with precomposed
characters, preserving the original column types. Usage:

    python normalize_bengali_nukta_parquet.py file1.parquet [file2.parquet ...]
"""
import os
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

REPL = [
    ('\u09a1\u09bc', '\u09dc'),  # U+09A1 + U+09BC -> U+09DC
    ('\u09a2\u09bc', '\u09dd'),  # U+09A2 + U+09BC -> U+09DD
    ('\u09af\u09bc', '\u09df'),  # U+09AF + U+09BC -> U+09DF
]


def normalize_py(v):
    if isinstance(v, str):
        for old, new in REPL:
            v = v.replace(old, new)
        return v
    if isinstance(v, list):
        return [normalize_py(x) for x in v]
    if isinstance(v, tuple):
        return tuple(normalize_py(x) for x in v)
    if isinstance(v, dict):
        return {(normalize_py(k) if isinstance(k, str) else k): normalize_py(x)
                for k, x in v.items()}
    return v


def normalize_column(col: pa.ChunkedArray) -> pa.ChunkedArray:
    t = col.type
    if pa.types.is_string(t) or pa.types.is_large_string(t):
        arr = col.combine_chunks()
        for old, new in REPL:
            arr = pc.replace_substring(arr, pattern=old, replacement=new)
        return pa.chunked_array([arr])
    if pa.types.is_dictionary(t):
        decoded = normalize_column(col.cast(t.value_type))
        return decoded.cast(t)
    # struct / list / map / anything else: rebuild via Python objects with the
    # exact original type so the schema never changes.
    values = normalize_py(col.to_pylist())
    return pa.chunked_array([pa.array(values, type=t)])


def process(path: Path) -> bool:
    pf = pq.ParquetFile(path)
    table = pf.read()
    new_cols = [normalize_column(table.column(i)) for i in range(table.num_columns)]
    new_table = pa.Table.from_arrays(new_cols, schema=table.schema)
    if table.equals(new_table):
        return False
    tmp = path.with_name(path.name + '.nukta_tmp')
    pq.write_table(new_table, tmp, compression='snappy')
    os.replace(tmp, path)
    return True


def main():
    for arg in sys.argv[1:]:
        p = Path(arg)
        done = process(p)
        print(('CHANGED ' if done else 'unchanged ') + str(p), flush=True)


if __name__ == '__main__':
    main()
