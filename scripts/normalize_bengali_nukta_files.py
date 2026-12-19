#!/usr/bin/env python3
"""Process an explicit list of files with normalize_file from
normalize_bengali_nukta.py (idempotent: files already normalized are
read and skipped, no rewrite).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from normalize_bengali_nukta import normalize_file  # noqa: E402


def main():
    listfile, report = Path(sys.argv[1]), Path(sys.argv[2])
    paths = [l.strip() for l in listfile.read_text(encoding='utf-8').splitlines() if l.strip()]
    done = changed = 0
    with report.open('w', encoding='utf-8') as rep:
        for p in paths:
            fp = Path(p)
            if not fp.is_file():
                continue
            done += 1
            try:
                res = normalize_file(fp)
            except OSError as e:
                print(f'ERROR {p}: {e}', flush=True)
                continue
            if res:
                changed += 1
                rep.write(json.dumps(res, ensure_ascii=False) + '\n')
                rep.flush()
                print(f"changed {res['total']:7d}  {p}", flush=True)
    print(f'DONE list={len(paths)} processed={done} changed={changed}', flush=True)


if __name__ == '__main__':
    main()
