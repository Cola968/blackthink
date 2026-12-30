"""speed under match conditions: 12 engine processes of one kind at the same time, kinds in turn. bench_par.py cfg.json ... [--rounds N]"""
import json,re,subprocess,sys,statistics as st,time
a=sys.argv[1:]; R=4
if '--rounds' in a: i=a.index('--rounds'); R=int(a[i+1]); del a[i:i+2]
C={p.replace('\\','/').split('/')[-1][:-5]:json.load(open(p)) for p in a}; V={k:[] for k in C}; N={}
for r in range(R):
    for k in (list(C) if r%2==0 else list(C)[::-1]):
        c=C[k]; ps=[subprocess.Popen([c['exe']],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) for _ in range(12)]
        for p in ps: p.stdin.write(f"setoption name EvalFile value {c['net']}\nbench 14\nquit\n"); p.stdin.flush()
        for p in ps:
            o=p.communicate()[0]; assert 'loaded' in o,k; N.setdefault(k,set()).add(re.search(r'searched: (\d+)',o)[1]); V[k].append(int(re.search(r'NPS: (\d+)',o)[1]))
b=st.mean(V[list(C)[0]])
for k,v in V.items(): print(f'{k:12} nodes {N[k]} mean {st.mean(v)/1e3:.0f}k  se {st.stdev(v)/len(v)**.5/1e3:.1f}k  relative {st.mean(v)/b:.3f}')
