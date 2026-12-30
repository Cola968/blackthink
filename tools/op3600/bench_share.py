"""speed of shared against private net memory: one process alone, 12 equal processes, 6 + 6 of two nets as in a match; kinds in turn.
Also the speed of nets (tag=cfg) with one process and with 12. bench_share.py ENGINE plain.bnn attack.bnn tag=net ...  [ROUNDS]"""
import os,re,statistics as st,subprocess,sys
E,PL,AT=sys.argv[1:4]; X=[a.split('=') for a in sys.argv[4:] if '=' in a]; R=int(sys.argv[-1]) if sys.argv[-1].isdigit() else 5
def start(net,priv,depth):
    e=dict(os.environ); e.pop('BT_PRIVATE_NET',None)
    if priv: e['BT_PRIVATE_NET']='1'
    p=subprocess.Popen([E],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env=e); p.stdin.write(f'setoption name EvalFile value {net}\nbench {depth}\nquit\n'); p.stdin.flush(); return p
def run(jobs):
    ps=[start(*j) for j in jobs]; o=[p.communicate()[0] for p in ps]; assert all('loaded' in x for x in o); return [int(re.search(r'NPS: (\d+)',x)[1]) for x in o]
C={}
for n,net in (('plain',PL),('attack',AT)):
    for m in ('private','shared'): C[f'{n} 1 process',m]=[(net,m=='private',13)]; C[f'{n} 12 processes',m]=[(net,m=='private',13)]*12
for m in ('private','shared'): C['match mix 6+6',m]=[(n,m=='private',13) for n in [PL,AT]*6]
V={}
for r in range(R):
    for (n,m),j in (list(C.items()) if r%2==0 else list(C.items())[::-1]): V.setdefault((n,m),[]).append(st.mean(run(j)))
for n in dict.fromkeys(k[0] for k in C):
    a,b=V[n,'private'],V[n,'shared']; d=[y/x-1 for x,y in zip(a,b)]; print(f'{n:20} private {st.mean(a)/1e3:.0f}k shared {st.mean(b)/1e3:.0f}k  gain {100*st.mean(d):+.1f}% +- {196*st.stdev(d)/len(d)**.5:.1f}',flush=True)
N={}
for r in range(R):
    for t,net in X:
        for k in (1,12): N.setdefault((t,k),[]).append(st.mean(run([(net,False,13)]*k)))
for (t,k),v in N.items(): print(f'{t:12} {k:2} processes {st.mean(v)/1e3:.0f}k +- {1.96*st.stdev(v)/len(v)**.5/1e3:.0f}k')
