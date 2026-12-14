import json, collections
from pathlib import Path

def items_of(p):
    d = json.loads(Path(p).read_text(encoding='utf-8'))
    return d['items'] if isinstance(d, dict) else d

a = items_of('data/good quality/bn_ja_pairs_300_399.json')
b = items_of('data/good quality/jp-bn.json')

print('--- jp-bn: first vs second occurrence of same id ---')
byid = collections.defaultdict(list)
for i, x in enumerate(b):
    byid[x['id']].append((i, x))
for id_ in [1, 2, 50, 100]:
    occ = byid[id_]
    print(f"\nid={id_} occurrences={len(occ)} indices={[o[0] for o in occ]}")
    for idx, x in occ:
        print(f"  [{idx}] cat={x['category']} bn={x['bn'][:110]}")
        print(f"       ja={x['ja'][:110]}")
    if len(occ) == 2:
        print('  bn identical?', occ[0][1]['bn'] == occ[1][1]['bn'], '| ja identical?', occ[0][1]['ja'] == occ[1][1]['ja'])

# exact duplicate bn
c = collections.Counter(x['bn'] for x in b)
dups = [k for k, v in c.items() if v > 1]
print('\nexact dup bn in jp-bn:', len(dups))
for d in dups:
    print([x['id'] for x in b if x['bn'] == d], d[:150])

# are first 100 and second 100 disjoint in bn?
first_bn = set(x['bn'] for x in b[:100]); second_bn = set(x['bn'] for x in b[100:])
print('jp-bn len', len(b), 'first100 ids', b[0]['id'], '-', b[99]['id'], 'second100 ids', b[100]['id'], '-', b[-1]['id'])
print('bn overlap first/second:', len(first_bn & second_bn))

# overlap between files
abn = set(x['bn'] for x in a); bbn = set(x['bn'] for x in b)
aja = set(x['ja'] for x in a); bja = set(x['ja'] for x in b)
print('overlap bn between files:', len(abn & bbn))
print('overlap ja between files:', len(aja & bja))

def show(items, ids, label):
    print(f'\n===== {label} =====')
    m = {x['id']: x for x in items}
    # for dup ids take first
    seen = {}
    for x in items:
        seen.setdefault(x['id'], x)
    for i in ids:
        x = seen.get(i)
        if x:
            print(f"\nid={i} [{x['category']}]\n BN: {x['bn']}\n JA: {x['ja']}")

show(a, [300, 301, 302, 303, 344, 355, 385, 396, 399], 'bn_ja_pairs sample')
show(b, [1, 5, 15, 17, 34, 81, 100], 'jp-bn first-occ sample')
# second occurrence sample: indices 100..110
print('\n===== jp-bn second block (idx 100-105) =====')
for x in b[100:106]:
    print(f"\nidx id={x['id']} [{x['category']}]\n BN: {x['bn']}\n JA: {x['ja']}")
print('\n===== jp-bn last 3 =====')
for x in b[-3:]:
    print(f"\nidx id={x['id']} [{x['category']}]\n BN: {x['bn']}\n JA: {x['ja']}")
