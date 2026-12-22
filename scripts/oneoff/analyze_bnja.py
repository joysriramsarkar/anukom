import json, re, sys, collections

path = 'data/good quality/bn_ja_all_by_category.json'
d = json.load(open(path, encoding='utf-8'))

recs = []
for cat, lst in d['categories'].items():
    for r in lst:
        recs.append(r)
recs.sort(key=lambda r: r['id'])
print('total recs', len(recs))
ids = [r['id'] for r in recs]
print('ids sequential 1..N:', ids == list(range(1, len(ids)+1)))

# duplicate ids
cnt = collections.Counter(ids)
print('dup ids:', [i for i,c in cnt.items() if c>1])

# duplicate bn / ja
bnc = collections.Counter(r['bn'] for r in recs)
jnc = collections.Counter(r['ja'] for r in recs)
print('dup bn count:', sum(1 for c in bnc.values() if c>1), 'dup ja count:', sum(1 for c in jnc.values() if c>1))
for b,c in bnc.items():
    if c>1:
        print('DUP BN:', c)
        for r in recs:
            if r['bn']==b:
                print('  id',r['id'],'source_file',r['source_file'],'source_id',r['source_id'])
                print('  bn:',b)
                print('  ja:',r['ja'])
for j,c in jnc.items():
    if c>1:
        print('DUP JA count', c)
        for r in recs:
            if r['ja']==j:
                print('  id',r['id'],'bn:',r['bn'])

# check id vs source_id
mism = [(r['id'], r['source_id'], r['source_file']) for r in recs if r['id'] != r['source_id']]
print('id!=source_id count:', len(mism))
print('sample:', mism[:20])

# scan bn for non-Bengali / Latin
latin_re = re.compile(r'[A-Za-z]')
cjk_re = re.compile(r'[\u3000-\u9fff\u3400-\u4dbf]')
kana_re = re.compile(r'[\u3040-\u309f]')

def classify_bn(t):
    flags=[]
    if latin_re.search(t): flags.append('LATIN')
    if cjk_re.search(t) or kana_re.search(t): flags.append('CJK/KANA')
    return flags

def classify_ja(t):
    flags=[]
    if latin_re.search(t): flags.append('LATIN')
    if any(ord(c)>0x1100 and ord(c)<0x2000 for c in t): flags.append('HANGUL/ARABIC')
    if any('\u0600'<=c<='\u06FF' for c in t): flags.append('ARABIC')
    if any('\u0600'<=c<='\u06FF' for c in t): pass
    return flags

susp = []
for r in recs:
    fb = classify_bn(r['bn'])
    fj = classify_ja(r['ja'])
    if fb or fj:
        susp.append((r['id'], fb, fj, r['bn'], r['ja']))
print('suspicious count:', len(susp))
for s in susp:
    print('--- id', s[0], s[1], s[2])
    print('  bn:', s[3])
    print('  ja:', s[4])
