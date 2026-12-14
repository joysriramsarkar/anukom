import json, collections, re
from pathlib import Path

def items_of(p):
    d = json.loads(Path(p).read_text(encoding='utf-8'))
    return d['items'] if isinstance(d, dict) else d

a = items_of('data/good quality/bn_ja_pairs_300_399.json')
b = items_of('data/good quality/jp-bn.json')

for label, items in [('bn_ja_pairs', a), ('jp-bn', b)]:
    print(f'\n===== {label} =====')
    # digits (ascii + bengali digits) presence mismatch
    dig = lambda s: re.findall(r'[0-9০-৯]+', s)
    mism = []
    for x in items:
        bd, jd = dig(x['bn']), dig(x['ja'])
        if bd or jd:
            mism.append((x['id'], bd, jd))
    print('items with digits:', mism[:10], 'count', len(mism))
    # unbalanced quotes
    badq = [x['id'] for x in items if x['bn'].count('“') != x['bn'].count('”') or x['ja'].count('「') != x['ja'].count('」')]
    print('unbalanced quotes:', badq)
    # near-dup: same first 25 chars of bn
    pref = collections.defaultdict(list)
    for i, x in enumerate(items):
        pref[x['bn'][:25]].append((i, x['id']))
    print('near-dup bn prefixes:', {k: v for k, v in pref.items() if len(v) > 1})
    # theme words frequency in bn
    for w in ['চা', 'ভোর', 'আলো', 'মন', 'সময়', 'প্রকৃতি', 'ভ্রমণ', 'বই']:
        print(f'  bn contains {w!r}:', sum(1 for x in items if w in x['bn']))

# the exact duplicate BN in jp-bn, both JA versions
print('\n--- duplicate BN in jp-bn (two JA versions) ---')
for i, x in enumerate(b):
    if x['bn'].startswith('অন্ধকার যত গভীর'):
        print(f"idx={i} id={x['id']} cat={x['category']}\n JA: {x['ja']}\n")
