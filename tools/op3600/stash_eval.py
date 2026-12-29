"""recount of a two-engine match (A, B): stash_eval.py games.pgn; games replayed after a pause: the later game of the same round and colour counts"""
import re,sys,math,random,collections
t=open(sys.argv[1],encoding='utf-8',errors='replace').read()
a=[dict(re.findall(r'\[(\w+) "([^"]*)"\]',b)) for b in re.split(r'(?=\[Event )',t) if b.strip()]
a=[x for x in a if x.get('Result') in('1-0','0-1','1/2-1/2')]
s=lambda x:.5 if x['Result'][1]=='/' else float((x['Result']=='1-0')==(x['White']=='A'))
e=lambda q:400*math.log10(q/(1-q))
def show(n,g):
    c=collections.Counter(map(s,g)); p=collections.defaultdict(list)
    for x in g:p[x['Round']].append(x)
    P=[(sum(map(s,v)),len(v)) for v in p.values()]; random.seed(1); B=[]
    for _ in range(10000):
        r=random.choices(P,k=len(P)); B.append(e(sum(x[0] for x in r)/sum(x[1] for x in r)))
    B.sort(); m=sum(map(s,g))/len(g)
    print(n,len(g),'W/D/L',c[1.0],c[.5],c[0.0],'%.2f %% Elo %+.1f [%.1f, %.1f]'%(100*m,e(m),B[250],B[9749]),'| pairs',len(p),'incomplete/bad',sum(len(v)!=2 or v[0]['White']==v[1]['White'] or v[0].get('FEN')!=v[1].get('FEN') for v in p.values()),'openings',len({x.get('FEN') for x in g}))
u={(x['Round'],x['White']):x for x in a}
show('counted',list(u.values())); show('all in PGN',a); print(collections.Counter(x.get('Termination') for x in a))
