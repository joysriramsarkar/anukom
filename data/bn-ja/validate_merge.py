#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""অনুক্রম bn-ja ব্যাচ যাচাই, ডুপ্লিকেট ফিল্টার ও মার্জ স্ক্রিপ্ট।

ব্যবহার:
  python3 scripts/validate_merge.py --check            # সব ব্যাচের রিপোর্ট
  python3 scripts/validate_merge.py --check --pat 'batch_05_p*.json'   # নির্দিষ্ট ব্যাচ
  python3 scripts/validate_merge.py --merge            # ফাইনাল মার্জ (id ১ থেকে)
"""
import argparse, glob, json, re, os
from collections import Counter, defaultdict

DATA = '/home/z/my-project/data'
JP_RE = re.compile(r'[\u3040-\u30ff\u31f0-\u31ff\u4e00-\u9fff\u3400-\u4dbf]')
BN_RE = re.compile(r'[\u0980-\u09ff]')
LAT_RE = re.compile(r'[A-Za-z]{4,}')
PUNCT = r'[\s।,;:\'\"()\[\]{}<>…\-—–!?.、。・「」『』]'

def nrm(s):
    return re.sub(PUNCT, '', s)

def trigrams(s):
    s = nrm(s)
    return set(zip(s, s[1:], s[2:])) if len(s) >= 3 else {(s,)}

def jac(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)

def load(pattern):
    rows, badfiles = [], []
    for f in sorted(glob.glob(os.path.join(DATA, pattern))):
        txt = open(f, encoding='utf-8').read().strip()
        if txt.startswith('```'):
            txt = re.sub(r'^```[^\n]*\n?', '', txt)
            txt = re.sub(r'\n?```$', '', txt).strip()
        try:
            data = json.loads(txt)
        except Exception as e:
            badfiles.append((f, str(e)[:100])); continue
        if not isinstance(data, list):
            badfiles.append((f, 'root not a list')); continue
        for o in data:
            o = dict(o); o['_src'] = os.path.basename(f); rows.append(o)
    return rows, badfiles

def check(rows):
    errs = []
    for o in rows:
        i = o.get('id')
        extra = set(o) - {'id', 'category', 'bn', 'ja', '_src'}
        if extra:
            errs.append((i, 'extra keys', sorted(extra)))
        missing = {'id', 'category', 'bn', 'ja'} - set(o)
        if missing:
            errs.append((i, 'missing keys', sorted(missing))); continue
        if not isinstance(o['id'], int) or isinstance(o['id'], bool):
            errs.append((i, 'id not int', type(o['id']).__name__)); continue
        bn, ja = o.get('bn'), o.get('ja')
        if not isinstance(bn, str) or not isinstance(ja, str):
            errs.append((i, 'bn/ja not str', '')); continue
        if not (60 <= len(bn) <= 430): errs.append((i, 'bn len', len(bn)))
        if not (30 <= len(ja) <= 280): errs.append((i, 'ja len', len(ja)))
        nbn = len([s for s in re.split(r'[।?!]', bn) if s.strip()])
        nja = len([s for s in re.split(r'[。!?]', ja) if s.strip()])
        if not (2 <= nbn <= 4): errs.append((i, 'bn sentences', nbn))
        if not (2 <= nja <= 4): errs.append((i, 'ja sentences', nja))
        if BN_RE.search(ja): errs.append((i, 'bengali chars in ja', ''))
        if JP_RE.search(bn): errs.append((i, 'japanese chars in bn', ''))
        m = LAT_RE.search(bn)
        if m: errs.append((i, 'latin run in bn', m.group()[:20]))
        m = LAT_RE.search(ja)
        if m: errs.append((i, 'latin run in ja (রিভিউ)', m.group()[:20]))
        if 'অন্ধকার যত গভীরই' in bn or '夜がどれほど深くても' in ja:
            errs.append((i, 'sample copy', ''))
    return errs

def find_dupes(rows):
    bybn, byja, dups = defaultdict(list), defaultdict(list), set()
    for o in rows:
        bybn[nrm(o['bn'])].append(o)
        byja[nrm(o['ja'])].append(o)
    for d in (bybn, byja):
        for v in d.values():
            if len(v) > 1:
                for o in v[1:]:
                    dups.add(o['id'])
    bycat = defaultdict(list)
    for o in rows:
        bycat[o['category']].append(o)
    near = []
    for cat in sorted(bycat):
        lst = sorted(bycat[cat], key=lambda o: o['id'])
        tg = [(o['id'], trigrams(o['bn']), trigrams(o['ja'])) for o in lst]
        for i in range(len(tg)):
            if tg[i][0] in dups: continue
            for j in range(i + 1, len(tg)):
                if tg[j][0] in dups: continue
                jb, jj = jac(tg[i][1], tg[j][1]), jac(tg[i][2], tg[j][2])
                if jb >= 0.60 or jj >= 0.60:
                    near.append((tg[i][0], tg[j][0], round(jb, 2), round(jj, 2)))
                    dups.add(tg[j][0])
    return dups, near

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pat', default='batch_*_p*.json')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--merge', action='store_true')
    ap.add_argument('--brief', action='store_true', help='ক্যাটাগরি-তালিকা ছাড়া সংক্ষিপ্ত রিপোর্ট')
    ap.add_argument('--out-json', default=os.path.join(DATA, 'merged_anukrom.json'))
    ap.add_argument('--out-jsonl', default=os.path.join(DATA, 'merged_anukrom.jsonl'))
    args = ap.parse_args()
    rows, badfiles = load(args.pat)
    print('parsed files:', len(set(o['_src'] for o in rows)), '| bad files:', len(badfiles))
    for f, e in badfiles[:5]:
        print('  BAD:', f, e)
    print('rows loaded:', len(rows))
    if not rows:
        return
    errs = check(rows)
    print('schema/quality errors:', len(errs))
    for e in errs[:15]:
        print('  ', e)
    ids = [o['id'] for o in rows]
    print('unique ids:', len(set(ids)), 'of', len(ids))
    if len(set(ids)) != len(ids):
        seen, d = set(), []
        for i in ids:
            if i in seen: d.append(i)
            seen.add(i)
        print('duplicate ids:', d[:10])
    dups, near = find_dupes(rows)
    print('dupe ids to drop (exact+near):', len(dups))
    if near:
        print('near-dup examples (keep,drop,jbn,jja):', near[:10])
    c = Counter(o['category'] for o in rows)
    print('categories:', len(c))
    if not args.brief:
        for k, v in sorted(c.items(), key=lambda x: -x[1]):
            print(f'  {v:4d}  {k}')
    op = Counter(nrm(o['bn'])[:4] for o in rows)
    hot = [(k, v) for k, v in op.most_common(10) if v > 3]
    if hot:
        print('hot bn openers:', hot)
    if args.merge:
        keep = [o for o in rows if o['id'] not in dups]
        keep.sort(key=lambda o: o['id'])
        out = [{'id': n + 1, 'category': o['category'], 'bn': o['bn'], 'ja': o['ja']}
               for n, o in enumerate(keep)]
        with open(args.out_json, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        with open(args.out_jsonl, 'w', encoding='utf-8') as f:
            for o in out:
                f.write(json.dumps(o, ensure_ascii=False, separators=(',', ':')) + '\n')
        st = Counter(o['category'] for o in out)
        with open(os.path.join(DATA, 'merged_stats.json'), 'w', encoding='utf-8') as f:
            json.dump(st, f, ensure_ascii=False, indent=1)
        print('MERGED: kept', len(out), '| dropped', len(rows) - len(keep),
              '| ->', args.out_json, '+', args.out_jsonl)

if __name__ == '__main__':
    main()
