"""speed A/B on positions that were not used for the profile: ab2.py NET DEPTH ROUNDS EXE ...  (12 positions, a few own moves deep, nodes must be identical)"""
import re,subprocess,sys,statistics as S,random,time
from pathlib import Path
D=Path(__file__).parent; P=(D/'test-pos.txt').read_text().split('\n'); net,dep,R,X=sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4:]; T={x:[] for x in X}; N={x:set() for x in X}; r=random.Random(1)
def one(x):
    p=subprocess.Popen([x],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True); p.stdin.write(f'setoption name EvalFile value {net}\nisready\n'); p.stdin.flush()
    while p.stdout.readline().strip()!='readyok': pass
    n=0; t=time.perf_counter()
    for f in P:
        p.stdin.write(f'ucinewgame\nposition fen {f}\ngo depth {dep}\n'); p.stdin.flush(); last=0
        for l in p.stdout:
            if m:=re.search(r' nodes (\d+)',l): last=int(m[1])
            if l.startswith('bestmove'): n+=last; break
    t=time.perf_counter()-t; p.stdin.write('quit\n'); p.stdin.flush(); p.wait(); return t,n
for i in range(R):
    o=X[:]; r.shuffle(o)
    for x in o: t,n=one(x); T[x].append(t); N[x].add(n)
print('nodes',N[X[0]],'IDENTICAL' if len(set().union(*N.values()))==1 else N)
for x in X: q=[a/c for a,c in zip(T[X[0]],T[x])]; print(x.split('/')[-1],'median s %.3f'%S.median(T[x]),'speed %.3f'%S.mean(q),'+- %.3f'%(1.96*S.stdev(q)/len(q)**.5 if len(q)>1 else 0))
