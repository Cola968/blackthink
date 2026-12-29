"""joint rating estimate from the calibration gauntlet: calib_eval.py games.pgn
reference values: CCRL Blitz 1 CPU, list of 25.12.2026 (computerchess.org.uk/ccrl/404), +- = 95 % as published. Units: logistic Elo, colour pairs resampled"""
import re,sys,json,collections,numpy as np
REF={'stash-37':(3421,11),'stockfish-11':(3564,15),'obsidian-7.0':(3573,15),'koivisto-8.0':(3592,10),'plentychess-0.3.0':(3593,12),'arasan-25.3':(3632,11),'stockfish-12':(3657,12),'stockfish-17':(3777,8)}
P=collections.defaultdict(lambda:collections.defaultdict(list)); W=collections.defaultdict(collections.Counter); T=collections.Counter(); bad=collections.Counter()
G={}; CO=collections.defaultdict(list); OP=collections.defaultdict(set)
for g in open(sys.argv[1],encoding='utf-8',errors='replace').read().split('[Event ')[1:]:
    h=dict(re.findall(r'\[(\w+) "([^"]*)"\]',g)); r=h['Result']; t=h.get('Termination')
    if r=='*' or 'abandon' in str(t): bad['unfinished']+=1; continue
    # a resumed fastchess replays the rounds that were open: keep the later game of the same round and colours, whatever its result
    k=(h['Round'],h['White'],h['Black']); bad['replayed after a resume, earlier game dropped']+=k in G; G[k]=(g,h,r,t)
for g,h,r,t in G.values():
    op=h.get('FEN') or tuple(re.findall(r'([a-h][1-8][a-h][1-8][qrbn]?) \{book\}',g)); OP[op].add(h['Round']); g=None
    a=h['White']=='G3'; o=h['Black'] if a else h['White']; s=.5 if r[:3]=='1/2' else float((r=='1-0')==a); P[o][h['Round'],op].append(s); CO[o,h['Round'],op].append(a); W[o]['W' if s==1 else 'D' if s==.5 else 'L']+=1; T[t]+=1
    if t and 'time' in t: bad[('time',h['White'] if (r=='0-1') else h['Black'])]+=1
rng=np.random.default_rng(3); O=[o for o in REF if o in P]; A={o:np.array([(sum(v),len(v)) for v in P[o].values()]) for o in O}; ex=lambda d:1/(1+10**(-d/400))
def joint(N,S,R):
    lo,hi=2800.,4600.
    for _ in range(50):
        m=(lo+hi)/2; lo,hi=(m,hi) if sum(S[o]-N[o]*ex(m-R[o]) for o in N)>0 else (lo,m)
    return m
N={o:A[o][:,1].sum() for o in O}; S={o:A[o][:,0].sum() for o in O}; ref={o:REF[o][0] for o in O}; best=joint(N,S,ref); B=4000; bs=[]; bt=[]; per={o:[] for o in O}
for _ in range(B):
    n={};s={}
    for o in O:
        x=A[o][rng.integers(0,len(A[o]),len(A[o]))]; n[o],s[o]=x[:,1].sum(),x[:,0].sum(); p=np.clip(s[o]/n[o],.5/n[o],1-.5/n[o]); per[o].append(400*np.log10(p/(1-p)))
    bs.append(joint(n,s,ref)); bt.append(joint(n,s,{o:rng.normal(REF[o][0],REF[o][1]/1.96) for o in O}))
print('opponent             ref   games   W   D   L  score  rel.Elo [95 %]            performance'); perf=[];var=[]
for o in O:
    p=np.clip(S[o]/N[o],.5/N[o],1-.5/N[o]); d=400*np.log10(p/(1-p)); q=np.quantile(per[o],[.025,.975]); perf.append(REF[o][0]+d); var.append(np.var(per[o])+(REF[o][1]/1.96)**2)
    print(f'{o:19} {REF[o][0]}  {N[o]:5} {W[o]["W"]:4}{W[o]["D"]:4}{W[o]["L"]:4}  {100*p:4.1f}% {d:+7.1f} [{q[0]:+.1f}, {q[1]:+.1f}]   {REF[o][0]+d:.1f}')
f=np.array(perf); v=np.maximum(np.array(var),1); w=1/v; k=len(f); mu=(w*f).sum()/w.sum(); Q=(w*(f-mu)**2).sum(); tau2=max(0,(Q-k+1)/(w.sum()-(w**2).sum()/w.sum())); w2=1/(v+tau2); re_=(w2*f).sum()/w2.sum(); se=w2.sum()**-.5
t975={1:12.71,2:4.30,3:3.18,4:2.78,5:2.57,6:2.45,7:2.36}.get(k-1,1.96)
c=lambda x:'%.1f .. %.1f'%tuple(np.quantile(x,[.025,.975]))
print(f'\ngames {sum(N.values())}, joint ML estimate {best:.1f}; 95 % games only {c(bs)}; games + list errors {c(bt)}')
print(f'with spread between opponents (random effects, t with {k-1} df): {re_:.1f}, 95 % {re_-t975*se:.1f} .. {re_+t975*se:.1f}; between-opponent sd {tau2**.5:.1f}, Q {Q:.1f} for {k-1} df')
for o in O:
    if k>1: print(f'  without {o:19} {joint({x:N[x] for x in O if x!=o},{x:S[x] for x in O if x!=o},ref):.1f}')
print('termination',dict(T),'problems',dict(bad),'incomplete pairs',sum(int((A[o][:,1]!=2).sum()) for o in O))
print('pairs with the same colour twice',sum(len(v)==2 and v[0]==v[1] for v in CO.values()),'| openings used in more than one pair',sum(len(v)>1 for v in OP.values()),'| pairs without a full 16-ply book line',sum(not isinstance(q,str) and len(q)!=16 for _,_,q in CO))
