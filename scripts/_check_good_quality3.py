import json, collections, random
from pathlib import Path

def items_of(p):
    d = json.loads(Path(p).read_text(encoding='utf-8'))
    return d['items'] if isinstance(d, dict) else d

a = items_of('data/good quality/bn_ja_pairs_300_399.json')
b = items_of('data/good quality/jp-bn.json')

for label, items in [('bn_ja_pairs', a), ('jp-bn', b)]:
    print(f'\n===== {label} =====')
    # JA register: sentence endings
    endings = collections.Counter()
    casual = 0
    for x in items:
        ja = x['ja']
        if 'よ。' in ja or 'ね。' in ja or ja.endswith('よ') or 'くれれば' in ja:
            casual += 1
        for end in ['です。', 'ます。', 'でした。', 'しました。', 'あります。', 'ことです。']:
            if end in ja:
                endings[end] += 1
    print('polite ending item counts:', dict(endings))
    print('casual-ish items (よ/ね/くれれば):', casual)
    # BN ending patterns
    bn_ends = collections.Counter()
    for x in items:
        sents = [s for s in x['bn'].split('।') if s.strip()]
        bn_ends[len(sents)] += 1
    ja_ends = collections.Counter()
    for x in items:
        ja_ends[x['ja'].count('。')] += 1
    print('bn sentence-count dist:', dict(sorted(bn_ends.items())))
    print('ja sentence-count dist:', dict(sorted(ja_ends.items())))
    mismatch = [(x['id'], x['bn'].count('।'), x['ja'].count('。')) for x in items if x['bn'].count('।') != x['ja'].count('。')]
    print('sentence-count mismatch items:', len(mismatch), mismatch[:15])
    # common BN words / repeated openings
    openings = collections.Counter(x['bn'][:15] for x in items)
    print('repeated bn openings >1:', [o for o, c in openings.items() if c > 1][:10])
    # last sentence templates sample
    lasts = [x['bn'].split('।')[-2].strip()[:40] for x in items[:5]]
    print('sample last sentences:', lasts)

print('\n--- jp-bn category order by index block ---')
for start in (0, 100):
    seq = []
    for x in b[start:start+100]:
        if not seq or seq[-1][0] != x['category']:
            seq.append([x['category'], 1, x['id']])
        else:
            seq[-1][1] += 1
    print(f'block@{start}:', seq)

print('\n--- random spot-check jp-bn (seeded) ---')
random.seed(7)
for x in random.sample(b, 4):
    print(f"\nid={x['id']} [{x['category']}]\n BN: {x['bn']}\n JA: {x['ja']}")
print('\n--- random spot-check bn_ja (seeded) ---')
for x in random.sample(a, 4):
    print(f"\nid={x['id']} [{x['category']}]\n BN: {x['bn']}\n JA: {x['ja']}")
