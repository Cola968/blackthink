"""where the calibration games are decided: calib_loss.py games.pgn; per opponent depth, speed, clock left; for G3's losses the ply at which each side first sees a lost/won game"""
import re,sys,statistics as st,collections
D=collections.defaultdict(lambda:collections.defaultdict(list)); LO=[]; col=collections.Counter()
for g in open(sys.argv[1],encoding='utf-8',errors='replace').read().split('[Event ')[1:]:
    h=dict(re.findall(r'\[(\w+) "([^"]*)"\]',g)); 
    if h['Result']=='*': continue
    a=h['White']=='G3'; o=h['Black'] if a else h['White']; s=.5 if h['Result'][:3]=='1/2' else float((h['Result']=='1-0')==a); col['white' if a else 'black',s]+=1
    M=[m.group(1) for m in re.finditer(r'\{([^}]*)\}',g)]; b,inc=map(float,h['TimeControl'].split('+')); used=[0,0]; ev=[[],[]]
    for i,m in enumerate(M):
        x=re.match(r'([+-]?M?[\d.]+|[+-]M\d+)/(\d+) ([\d.]+)s, n=(\d+)',m)
        if not x: continue
        me=int((i%2==0)==a); e=x[1]; v=(99 if e[0]!='-' else -99) if 'M' in e else float(e); t=float(x[3]); used[me]+=t-inc
        ev[me].append((i,v)); 
        if i<80: k='me' if me else 'op'; D[o][k+'d'].append(int(x[2])); D[o][k+'t'].append(t); D[o][k+'n'].append(int(x[4]))
    D[o]['left'].append(b-used[1]); D[o]['oleft'].append(b-used[0]); D[o]['len'].append(len(M))
    if s==0:
        f=lambda L,c:next((i for i,v in L if c(v)),None); mx=max(v for i,v in ev[1]) if ev[1] else 0
        LO.append((o,'W' if a else 'B',len(M),f(ev[1],lambda v:v<-1),f(ev[0],lambda v:v>1),round(mx,2),round(b-used[1])))
print(dict(col))
for o,d in D.items(): print(f"{o:18} depth {st.mean(d['med']):.1f}/{st.mean(d['opd']):.1f} s/move {st.mean(d['met']):.2f}/{st.mean(d['opt']):.2f} Mn/move {st.mean(d['men'])/1e6:.2f}/{st.mean(d['opn'])/1e6:.2f} clock left {st.median(d['left']):.0f}/{st.median(d['oleft']):.0f} plies {st.mean(d['len']):.0f}")
print('losses: opponent, colour, plies, ply own eval < -1, ply opponent eval > 1, best own eval, clock left'); [print(*x) for x in LO]
d=[x[3]-x[4] for x in LO if x[3] and x[4]]; print('G3 sees it later than the opponent by plies: median',st.median(d),'n',len(d),'first ply median',st.median([x[4] for x in LO if x[4]]))
