#!/usr/bin/env python3
"""Remove every remaining U+09BC NUKTA from string columns of Parquet files.

Preserves column types and schema. Usage:
    python strip_leftover_nukta_parquet.py file1.parquet [file2.parquet ...]
"""
import os
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

NUKTA = '\u09bc'


def strip_py(v):
    if isinstance(v, str):
        return v.replace(NUKTA, '')
    if isinstance(v, list):
        return [strip_py(x) for x in v]
    if isinstance(v, tuple):
        return tuple(strip_py(x) for x in v)
    if isinstance(v, dict):
        return {(strip_py(k) if isinstance(k, str) else k): strip_py(x) for k, x in v.items()}
    return v


def strip_column(col: pa.ChunkedArray) -> pa.ChunkedArray:
    t = col.type
    if pa.types.is_string(t) or pa.types.is_large_string(t):
        arr = col.combine_chunks()
        arr = pc.replace_substring(arr, pattern=NUKTA, replacement='')
        return pa.chunked_array([arr])
    if pa.types.is_dictionary(t):
        return strip_column(col.cast(t.value_type)).cast(t)
    values = strip_py(col.to_pylist())
    return pa.chunked_array([pa.array(values, type=t)])


def process(path: Path) -> bool:
    table = pq.ParquetFile(path).read()
    new_cols = [strip_column(table.column(i)) for i in range(table.num_columns)]
    new_table = pa.Table.from_arrays(new_cols, schema=table.schema)
    if table.equals(new_table):
        return False
    tmp = path.with_name(path.name + '.strip_tmp')
    pq.write_table(new_table, tmp, compression='snappy')
    os.replace(tmp, path)
    return True


def main():
    for arg in sys.argv[1:]:
        p = Path(arg)
        print(('CHANGED ' if process(p) else 'unchanged ') + str(p), flush=True)


if __name__ == '__main__':
    main()
