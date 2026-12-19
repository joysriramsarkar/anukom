#!/usr/bin/env python3
"""Strip every remaining standalone U+09BC NUKTA from a list of text files.

After precomposed normalization, any remaining nukta is a leftover
(double nukta, misplaced mark, or a mark on a letter that has no
precomposed form). This removes them. Only text extensions are touched;
binary model files are never modified.

Usage: strip_leftover_nukta.py <listfile> <logfile>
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
NUKTA = b'\xe0\xa6\xbc'
CHUNK = 16 * 1024 * 1024
OVERLAP = 2  # len(NUKTA) - 1


def strip_file(path: Path):
    removed = 0
    tmp = path.with_name(path.name + '.strip_tmp')
    st = path.stat()
    with path.open('rb') as fin, tmp.open('wb') as fout:
        carry = b''
        while True:
            chunk = fin.read(CHUNK)
            eof = not chunk
            buf = carry + chunk
            c = buf.count(NUKTA)
            if c:
                removed += c
                buf = buf.replace(NUKTA, b'')
            if eof:
                fout.write(buf)
                fout.flush()
                os.fsync(fout.fileno())
                break
            fout.write(buf[:-OVERLAP])
            carry = buf[-OVERLAP:]
            fout.flush()
            os.fsync(fout.fileno())
    if removed == 0:
        tmp.unlink()
        return None
    os.chmod(tmp, st.st_mode)
    os.replace(tmp, path)
    return removed


def main():
    listfile, logfile = Path(sys.argv[1]), Path(sys.argv[2])
    paths = [l.strip() for l in listfile.read_text(encoding='utf-8').splitlines() if l.strip()]
    done = 0
    with logfile.open('w', encoding='utf-8') as log:
        for p in paths:
            fp = Path(p)
            ext = fp.name.rsplit('.', 1)[-1].lower() if '.' in fp.name else ''
            if ext not in TEXT_EXT or not fp.is_file():
                log.write(json.dumps({'path': p, 'skipped': True}) + '\n')
                continue
            try:
                n = strip_file(fp)
            except OSError as e:
                log.write(json.dumps({'path': p, 'error': str(e)}) + '\n')
                continue
            done += 1
            if n:
                log.write(json.dumps({'path': p, 'removed': n}) + '\n')
                log.flush()
                print(f'stripped {n:6d}  {p}', flush=True)
    print(f'DONE processed={done}', flush=True)


if __name__ == '__main__':
    main()
