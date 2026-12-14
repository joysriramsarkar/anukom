import json, collections, statistics
from pathlib import Path

def load(p):
    d = json.loads(Path(p).read_text(encoding='utf-8'))
    if isinstance(d, dict):
        return d.get('items', []), d
    return d, None

def scripts(s):
    bn = sum(1 for c in s if 0x0980 <= ord(c) <= 0x09FF)
    ja = sum(1 for c in s if 0x3040 <= ord(c) <= 0x30FF or 0x4E00 <= ord(c) <= 0x9FFF)
    latin = sum(1 for c in s if 'a' <= c.lower() <= 'z')
    return bn, ja, latin

for name in ['data/good quality/bn_ja_pairs_300_399.json', 'data/good quality/jp-bn.json']:
    items, meta = load(name)
    print(f'\n===== {name} =====')
    if meta:
        print('meta title/total:', meta.get('title'), meta.get('total'))
    print('items:', len(items))
    ids = [x.get('id') for x in items]
    idset = set(ids)
    print('id range:', min(ids), max(ids), 'unique:', len(idset))
    missing = [i for i in range(min(ids), max(ids)+1) if i not in idset]
    print('missing ids:', missing[:20], 'count', len(missing))
    print('duplicate ids:', [k for k, v in collections.Counter(ids).items() if v > 1])
    print('categories:', dict(collections.Counter(x.get('category') for x in items)))
    bns = [x.get('bn', '') for x in items]
    jas = [x.get('ja', '') for x in items]
    print('unique bn:', len(set(bns)), 'unique ja:', len(set(jas)))
    print('keys:', dict(collections.Counter(tuple(sorted(x.keys())) for x in items)))
    bl = [len(x) for x in bns]
    jl = [len(x) for x in jas]
    ratios = [len(j)/max(len(b), 1) for b, j in zip(bns, jas)]
    def q(a):
        a = sorted(a)
        return f"min={a[0]} p10={a[len(a)//10]} median={statistics.median(a):.0f} p90={a[int(len(a)*0.9)]} max={a[-1]}"
    print('bn chars:', q(bl))
    print('ja chars:', q(jl))
    print(f"ja/bn ratio: min={min(ratios):.2f} median={statistics.median(ratios):.2f} max={max(ratios):.2f}")
    idx = sorted(range(len(items)), key=lambda i: ratios[i])
    print('lowest ratio:', [(items[i].get('id'), round(ratios[i], 2), bl[i], jl[i]) for i in idx[:5]])
    print('highest ratio:', [(items[i].get('id'), round(ratios[i], 2), bl[i], jl[i]) for i in idx[-5:]])
    print('shortest bn:', [(items[i].get('id'), bl[i]) for i in sorted(range(len(items)), key=lambda i: bl[i])[:5]])
    print('longest bn:', [(items[i].get('id'), bl[i]) for i in sorted(range(len(items)), key=lambda i: bl[i])[-5:]])
    bad = []
    for x in items:
        bbn, bja, blat = scripts(x.get('bn', ''))
        jbn, jja, jlat = scripts(x.get('ja', ''))
        issues = []
        if bbn < len(x.get('bn', '')) * 0.5:
            issues.append(f'bn-script-low {bbn}')
        if jja < 10:
            issues.append(f'ja-script-low {jja}')
        if blat > 20:
            issues.append(f'bn-latin {blat}')
        if jlat > 20:
            issues.append(f'ja-latin {jlat}')
        if issues:
            bad.append((x.get('id'), issues))
    print('script anomalies count', len(bad), bad[:20])
    print('bn sentence end avg:', round(statistics.mean([x.count('।') + x.count('.') for x in bns]), 2))
    print('ja sentence end avg:', round(statistics.mean([x.count('。') for x in jas]), 2))
    print('empty:', sum(1 for x in bns + jas if not x.strip()))
    # latin words detail
    for x in items:
        if scripts(x.get('bn', ''))[2] > 5 or scripts(x.get('ja', ''))[2] > 5:
            print(' latin>', x.get('id'), repr(x.get('bn', '')[:80]), '|', repr(x.get('ja', '')[:80]))
