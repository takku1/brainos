import collections
import json
import sys
D = sys.argv[1]
main = json.load(open(D + '/main.json')); sem = json.load(open(D + '/semantic.json')); llm = json.load(open(D + '/llm.json'))
by = collections.defaultdict(dict)
for x in main + sem + llm:
    by[(x['family'], x['seed'])][x['arm']] = x
fails = collections.defaultdict(list)
EXACT = {'v2-exact-member', 'v2-exact-ordered', 'v2-documented-range', 'h-quota-documented'}
flops = lambda x: x['resources']['declared_flops']
for (fam, seed), arms in sorted(by.items()):
    a = arms['adaptive']; rep = a['representation']; tag = '%s/%d' % (fam, seed % 1000)
    for arm in ('adaptive', 'retained'):
        x = arms.get(arm)
        if x is None: continue
        if rep in ('G1', 'none') and x['errors']:
            fails['B1' if arm == 'adaptive' else 'B5'].append((tag, arm, 'errors', x['errors'], x['false_accept'], x['false_reject']))
        if rep == 'E' and x['errors'] > 2:
            fails['B2' if arm == 'adaptive' else 'B5'].append((tag, arm, 'errors', x['errors'], x['false_accept'], x['false_reject']))
    if rep == 'G1' and a['decided'] < 0.8 * a['cases']:
        fails['B1'].append((tag, 'decided', a['decided'], a['cases'], a['status']))
    s = arms.get('semantic')
    if s is None: fails['B3'].append((tag, 'missing'))
    elif s['errors'] > a['errors'] + 2: fails['B3'].append((tag, s['errors'], a['errors']))
    if fam in EXACT:
        ratio = flops(a) / max(1, flops(arms['structural']))
        if a['errors'] or ratio > 0.15: fails['B4'].append((tag, a['errors'], round(ratio, 3), a['status']))
    ch = a.get('change')
    if ch:
        lim = 0 if fam == 'h-changing' else 2
        if ch['adapted_errors'] > lim: fails['B6'].append((tag, ch))
    for arm in ('adaptive', 'retained', 'semantic'):
        x = arms.get(arm)
        if x is None: continue
        d = x.get('deficiency')
        if x['decided'] == 0 and not (d and d.get('evidence', 0) >= 1): fails['B7'].append((tag, arm, x.get('status'), d))
        if x.get('rules') and d: fails['B7'].append((tag, arm, 'skill with deficiency', x.get('status')))
        if x['resources']['probes'] > 48 or flops(x) > 100e6:
            fails['B8'].append((tag, arm, x['resources']['probes'], round(flops(x) / 1e6, 1)))
print('instances', len(by))
for b in ('B1','B2','B3','B4','B5','B6','B7','B8'):
    print(b, 'PASS' if not fails[b] else 'FAIL %d' % len(fails[b]))
    for f in fails[b][:12]: print('   ', f)
# summaries
agg = collections.defaultdict(lambda: [0,0,0,0])
for arms in by.values():
    for arm, x in arms.items():
        g = agg[arm]; g[0]+=x['errors']; g[1]+=x['decided']; g[2]+=x['cases']; g[3]+=flops(x)
for arm,(e,d,c,f) in sorted(agg.items()): print('%-10s errors %5d decided %5d/%d flops %.0fM' % (arm,e,d,c,f/1e6))
st = collections.Counter(x['arms'] if False else arms['adaptive']['status'] for arms in by.values()); print(st)
