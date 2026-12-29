"""time use, depth, speed and evaluation swings per engine from a match PGN: ana_final.py games.pgn"""
import re,sys,collections,statistics as st
G=open(sys.argv[1],encoding='utf-8',errors='replace').read().split('[Event ')[1:]
rx=re.compile(r'\{\s*([+-]?(?:M?[\d.]+|M\d+))/(\d+)\s+([\d.]+)s?[^}]*?\}'); rn=re.compile(r'n=(\d+)|nodes=(\d+)')
D={k:dict(t=collections.defaultdict(list),d=collections.defaultdict(list),n=[],tt=[],left=[],used=[],sw=0,mv=0) for k in 'AB'}; plies=[]
bt,inc=10,.1
for g in G:
    h=dict(re.findall(r'\[(\w+) "([^"]*)"\]',g)); body=g[g.rfind(']\n')+2:]; c=re.findall(r'\{([^}]*)\}',body)
    side=1 if ' b ' in h.get('FEN',' w ') else 0; w=h['White']; cl={'A':bt,'B':bt}; k={'A':0,'B':0}; last={}; plies.append(len(c))
    for i,x in enumerate(c):
        e=(w if (i+side)%2==0 else ('B' if w=='A' else 'A')); m=re.match(r'\s*([+-]?[\dM.]+)/(\d+)\s+([\d.]+)',x)
        if not m: continue
        s,d,t=m[1],int(m[2]),float(m[3]); q=D[e]; b=min(k[e]//10,8); q['t'][b].append(t); q['d'][b].append(d); cl[e]+=inc-t; k[e]+=1; q['mv']+=1
        z=re.search(r'n(?:odes)?=(\d+)',x)
        if z and t>0: q['n'].append(int(z[1])); q['tt'].append(t)
        if 'M' not in s:
            v=float(s)
            if e in last and abs(last[e])<2 and last[e]-v>=1: q['sw']+=1
            last[e]=v
    for e in 'AB': D[e]['left'].append(cl[e])
print(len(G),'games, plies median',st.median(plies))
for e in 'AB':
    q=D[e]; print(e,'time per move by own move 0-9,10-19..',[round(st.mean(q['t'][b]),3) for b in sorted(q['t'])]); print('  depth',[round(st.mean(q['d'][b]),1) for b in sorted(q['d'])])
    l=sorted(q['left']); print('  clock left at the end median',round(st.median(l),2),'p10',round(l[len(l)//10],2),'p90',round(l[len(l)*9//10],2),'| knodes/s',round(sum(q['n'])/max(sum(q['tt']),1e-9)/1000),'| swings per 1000 moves',round(1000*q['sw']/q['mv'],1))
