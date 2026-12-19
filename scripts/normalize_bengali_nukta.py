#!/usr/bin/env python3
"""Normalize Bengali nukta letters to precomposed code points.

Converts decomposed sequences (base letter + U+09BC NUKTA) into the
precomposed characters:
    U+09A1 U+09BC  ->  U+09DC  (dda+rra)
    U+09A2 U+09BC  ->  U+09DD  (ddha+rha)
    U+09AF U+09BC  ->  U+09DF  (ya+yy)

Also repairs an earlier faulty pass that wrote invalid byte sequences
E0 A6 DC / E0 A6 DD / E0 A6 DF (these can never occur in valid UTF-8, so
they are unambiguous) to the correct encodings of U+09DC / U+09DD / U+09DF.

Text files are rewritten in place (streamed, atomic replace) only when a
change occurs. Per-file counts are appended to a JSONL report.
Binary/model/venv/git files are skipped.
"""
import json
import os
import sys
from pathlib import Path

TEXT_EXT = {
    'jsonl', 'json', 'md', 'py', 'txt', 'bn', 'en', 'ja', 'dev', 'devtest',
    'br', '12', 'yaml', 'yml', 'toml', 'cfg', 'ini', 'csv', 'tsv', 'srt',
    'xml', 'html', 'js', 'ts', 'sh', 'ipynb',
}
SKIP_DIRS = ('.git/', '.venv/', 'checkpoints/', 'models/', '__pycache__/', 'node_modules/')

# Invalid leftovers of the faulty pass -> correct precomposed characters.
REPAIR = [
    (b'\xe0\xa6\xdc', b'\xe0\xa7\x9c'),  # bogus -> U+09DC
    (b'\xe0\xa6\xdd', b'\xe0\xa7\x9d'),  # bogus -> U+09DD
    (b'\xe0\xa6\xdf', b'\xe0\xa7\x9f'),  # bogus -> U+09DF
]
# Decomposed (base + nukta) -> precomposed.
REPL = [
    (b'\xe0\xa6\xa1\xe0\xa6\xbc', b'\xe0\xa7\x9c'),  # U+09A1 U+09BC -> U+09DC
    (b'\xe0\xa6\xa2\xe0\xa6\xbc', b'\xe0\xa7\x9d'),  # U+09A2 U+09BC -> U+09DD
    (b'\xe0\xa6\xaf\xe0\xa6\xbc', b'\xe0\xa7\x9f'),  # U+09AF U+09BC -> U+09DF
]
NUKTA = b'\xe0\xa6\xbc'
MAX_PAT = max(len(o) for o, _ in REPL + REPAIR)
CHUNK = 16 * 1024 * 1024


def normalize_file(path: Path):
    repaired = [0, 0, 0]
    counts = [0, 0, 0]
    nukta_total = 0
    tmp = path.with_name(path.name + '.nukta_tmp')
    st = path.stat()
    with path.open('rb') as fin, tmp.open('wb') as fout:
        carry = b''
        while True:
            chunk = fin.read(CHUNK)
            eof = not chunk
            buf = carry + chunk
            # Replace on the whole buffer first, then hold back the last
            # MAX_PAT-1 bytes so no pattern can be split across the write
            # boundary (replacements are idempotent under re-processing).
            nukta_total += buf.count(NUKTA)
            for k, (old, new) in enumerate(REPAIR):
                c = buf.count(old)
                if c:
                    repaired[k] += c
                    buf = buf.replace(old, new)
            for k, (old, new) in enumerate(REPL):
                c = buf.count(old)
                if c:
                    counts[k] += c
                    buf = buf.replace(old, new)
            if eof:
                fout.write(buf)
                fout.flush()
                os.fsync(fout.fileno())
                break
            fout.write(buf[:-MAX_PAT + 1])
            carry = buf[-MAX_PAT + 1:]
            fout.flush()
            os.fsync(fout.fileno())
    total = sum(repaired) + sum(counts)
    if total == 0:
        tmp.unlink()
        return None
    os.chmod(tmp, st.st_mode)
    os.replace(tmp, path)
    return {
        'path': str(path),
        'repaired': repaired,
        'dz': counts[0], 'dhh': counts[1], 'yy': counts[2],
        'total': total, 'leftover_nukta': nukta_total - sum(counts),
    }


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
    report = Path(sys.argv[2] if len(sys.argv) > 2 else '.nukta_normalize_report.jsonl')
    nfiles = nchanged = 0
    totals = {'repaired': [0, 0, 0], 'dz': 0, 'dhh': 0, 'yy': 0, 'leftover_nukta': 0}
    with report.open('w', encoding='utf-8') as rep:
        for dirpath, dirnames, filenames in os.walk(root):
            rel = Path(dirpath, '').as_posix() + '/'
            rel = rel.lstrip('./')
            dirnames[:] = [d for d in dirnames
                           if not any((rel + d + '/').startswith(s) for s in SKIP_DIRS)]
            for fn in filenames:
                p = Path(dirpath) / fn
                ext = fn.rsplit('.', 1)[-1].lower() if '.' in fn else ''
                if ext not in TEXT_EXT or not p.is_file():
                    continue
                nfiles += 1
                try:
                    res = normalize_file(p)
                except OSError as e:
                    print(f'ERROR {p}: {e}', flush=True)
                    continue
                if res:
                    nchanged += 1
                    for k in ('dz', 'dhh', 'yy', 'leftover_nukta'):
                        totals[k] += res[k]
                    for k in range(3):
                        totals['repaired'][k] += res['repaired'][k]
                    rep.write(json.dumps(res, ensure_ascii=False) + '\n')
                    rep.flush()
                    print(f"changed {res['total']:7d}  {res['path']}", flush=True)
    print(f'DONE scanned={nfiles} changed={nchanged} totals={totals}', flush=True)


if __name__ == '__main__':
    main()
