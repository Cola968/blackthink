import re,sys
from collections import Counter
p=sys.argv[1]; T=open(f'matches/{p}/games.pgn',errors='replace').read().split('[Event ')[1:]; o=Counter(); bad=0; drop=Counter(); mv=Counter()
for g in T:
    w=re.search(r'\[White "(.)"',g)[1]; b='B' if w=='A' else 'A'; s=w if re.search(r'\[FEN "[^ ]+ (.)',g)[1]=='w' else b; r=re.search(r'\[Result "(.*?)"',g)[1]; V={'A':[],'B':[]}
    X=re.findall(r'\{([+-]?)(M?[\d.]+)/\d+ ',g); bad+=len(X)!=len(re.findall(r'n=\d+',g))
    for a,x in X: v=99 if 'M' in x else float(x); V[s].append(-v if a=='-' else v); s='B' if s=='A' else 'A'
    for e in 'AB':
        q=V[e]; res='S' if r==('1-0' if w==e else '0-1') else 'R' if r=='1/2-1/2' else 'N'
        for th in (2,4,6):
            k=best=0
            for v in q: k=k+1 if v>=th else 0; best=max(best,k)
            if best>=3: o[(e,th,res)]+=1
        for i in range(1,len(q)):
            if abs(q[i-1])<2: mv[e]+=1; drop[e]+=q[i]-q[i-1]<=-1
print(p,'Zuordnungsfehler',bad,'|',' '.join(f'{e}>={t}: S{o[(e,t,"S")]} R{o[(e,t,"R")]} N{o[(e,t,"N")]}' for e in 'AB' for t in (2,4,6)),'| Einbrueche>=1 je 1000 Zuege',{e:round(1000*drop[e]/mv[e],1) for e in 'AB'})
