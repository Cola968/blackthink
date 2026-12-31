"""speed A/B of our engines on core 0, alternating order: ab.py NET DEPTH ROUNDS EXE EXE ...   node counts must be identical"""
import re,subprocess,sys,statistics as S,random
net,dep,R,X=sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4:]; T={x:[] for x in X}; N=set(); r=random.Random(1)
for i in range(R):
    o=X[:]; r.shuffle(o)
    for x in o:
        t=subprocess.run([x],input=f'setoption name EvalFile value {net}\nbench {dep}\nquit\n',capture_output=True,text=True).stdout; N.add(re.search(r'Nodes searched: (\d+)',t)[1]); T[x].append(int(re.search(r'Time \(ms\): (\d+)',t)[1]))
print('node counts',N,'IDENTICAL' if len(N)==1 else 'DIFFERENT!'); b=T[X[0]]
for x in X: q=[a/c for a,c in zip(b,T[x])]; print(x.split('/')[-1],'median ms',S.median(T[x]),'speed against first %.3f'%S.median(q),'spread',round(min(q),3),round(max(q),3), '+- %.3f'%(1.96*S.stdev(q)/len(q)**.5 if x!=X[0] else 0))
