"""report of the loss analysis by the classes fixed on 30.12. (OP3700-FEHLERANALYSE.md); written before stage 2 had results. loss_report.py STAGE1 STAGE2   dev half only
confirmed error = all three deep references see the played move at least 0.05 expected points worse than their best move"""
import collections,json,math,random,sys
S1=[g for g in map(json.loads,open(sys.argv[1])) if g['split']=='dev']; S2=[t for t in map(json.loads,open(sys.argv[2])) if t['split']=='dev']; assert S1 and S2
X=[(p[2],g['res'],len(g['P'])) for g in S1 for p in g['P'] if abs(p[2])<1500]
def nll(k): return sum(-(r*math.log(q)+(1-r)*math.log(1-q))/n for s,r,n in X for q in [min(1-1e-9,max(1e-9,1/(1+math.exp(-s/k))))])
K=min(range(60,500,10),key=nll); W=lambda s:1/(1+math.exp(-s/K)); print(f'games {len(S1)}, moments {len(S2)}, own scale K={K} (half of the games are losses by construction, so K is only a scale)')
def cls(t):
    R,p=t['R'],t['played']; L=[W(R[k]['s'])-W(R[k]['played']) for k in ('deep-base','deep-lmr','deep-other')]; new=lambda k:R[k]['m']!=p
    if min(L)>=.05:
        if new('n100000'): return 'not repeatable',min(L)
        if new('placebo'): return 'chance (placebo finds it too)',min(L)
        a,b=new('lmr'),new('prune'); return ('reduction and pruning' if a and b else 'reduction' if a else 'pruning' if b else 'horizon'),min(L)
    if max(L)<.05:
        far=abs(W(R['n100000']['s'])-W(R['deep-base']['played']))>=.10; same=all(not new(k) for k in ('n25000','n100000','n400000','n800000')); return ('evaluation' if far or (same and t['drop']>=.06) else 'move was fine'),max(L)
    return 'unclear (references disagree)',sorted(L)[1]
key=[(t,*cls(t)) for t in S2 if t['cls']=='key']; ctl=[(t,*cls(t)) for t in S2 if t['cls']=='control']; big={}
for t,c,l in key:
    if t['game'] not in big or t['drop']>big[t['game']][0]['drop']: big[t['game']]=(t,c,l)
nk,nc=len(key),len(ctl); ck,cc=(collections.Counter(c for _,c,_ in z) for z in (key,ctl)); cb=collections.Counter(c for _,c,_ in big.values())
print(f'{"class":32}{"key":>6}{"share":>8}{"control":>9}{"share":>8}{"largest drop of a game":>24}{"mean drop":>11}')
for c,n in ck.most_common(): print(f'{c:32}{n:6}{n/nk:8.1%}{cc[c]:9}{cc[c]/max(1,nc):8.1%}{cb[c]:24}{sum(t["drop"] for t,k,_ in key if k==c)/n:11.3f}')
print('other classes only in controls',{c:n for c,n in cc.items() if c not in ck})
def rate(z,k): z=[t for t,c,_ in z]; return sum(t['R'][k]['m']!=t['R']['n100000']['m'] for t in z)/max(1,len(z))
for n,z in (('key',key),('control',ctl)): print(n,'move changes against 100,000 nodes:',{k:f'{rate(z,k):.1%}' for k in ('placebo','lmr','prune','n400000','n800000')})
conf=[(t,l) for t,c,l in key if min(W(t['R'][k]['s'])-W(t['R'][k]['played']) for k in ('deep-base','deep-lmr','deep-other'))>=.05 and t['R']['n100000']['m']==t['played']]
if conf:
    f=lambda k:[t['R'][k]['m']!=t['played'] for t,_ in conf]; r=random.Random(1); print('confirmed errors the engine repeats:',len(conf),'| found with',{k:f'{sum(f(k))}' for k in ('placebo','lmr','prune','n400000','n800000')})
    for k in ('lmr','prune'):
        d=[a-b for a,b in zip(f(k),f('placebo'))]; b=sorted(sum(r.choice(d) for _ in d)/len(d) for _ in range(4000)); print(f'  {k} minus placebo {sum(d)/len(d):+.1%} [{b[100]:+.1%}, {b[3899]:+.1%}]')
def conv(g):
    n=0
    for p in g['P']:
        if p[1]: n=n+1 if W(p[2])>=.75 else 0
        if n>=4: return True
    return False
for a,z in (('lost',[g for g in S1 if g['res']==0]),('drawn',[g for g in S1 if g['res']==.5]),('won',[g for g in S1 if g['res']==1])): print(f'clear advantage for four own moves in a row, {a}: {sum(map(conv,z))} of {len(z)}')
