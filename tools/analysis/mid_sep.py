"""Quiet single-core separation test (diagnostic only, NOT training data): scaling vs NNUE vs search error on 600 middlegame positions
(move 12-24, from A8F external-calibration games; 300 lost + 300 drawn; seed 1). Reference = Stockfish 64k nodes (judge only).
Columns per position (side-to-move POV, cp capped +-1000): a1 (1 node), a2500,a5000,a10000,a25000,a64000 (A8F, same net), sf8k, sf64k, plus features."""
import json,random,gzip,chess,chess.engine,sys
from pathlib import Path
H=Path(__file__).parent;W=H.parents[1];C=lambda x:max(-1000,min(1000,x))
exe=str(W/'n51-night-2026-12-12/n6pilot/rc-package1/package/blackthink.exe');net=str(W/'gen2-run/champions/h512-a8f.bnn')
if not Path(net).exists(): net=str(W/'gen2-run/h512-a8f.bnn')
sf=str(W/'stockfish/stockfish/stockfish-windows-x86-64-universal.exe')
R=[]
for opp in('sonnet-5.5','opus-5.5','fable-5.2'):
    p=H/f'scan-a8f-{opp}.jsonl'
    f=p.open(encoding='utf-8') if p.exists() else gzip.open(W/'bt-nr/docs/V0.5/artifacts/n6-a8f-analysis'/f'scan-a8f-{opp}.jsonl.gz','rt',encoding='utf-8')
    for l in f:
        r=json.loads(l)
        if 12<=r['move_no']<=24 and r['res'] in(0,0.5):R.append(r)
random.seed(1);L=[r for r in R if r['res']==0];D=[r for r in R if r['res']==0.5]
rows=random.sample(L,min(300,len(L)))+random.sample(D,min(300,len(D)))
a=chess.engine.SimpleEngine.popen_uci(exe);a.configure({'EvalFile':net,'Threads':1,'Hash':64,'Move Overhead':0})
s=chess.engine.SimpleEngine.popen_uci(sf);s.configure({'Threads':1,'Hash':64})
V=lambda e,b,n:C(e.analyse(b,chess.engine.Limit(nodes=n))['score'].pov(b.turn).score(mate_score=10000))
def feat(b):
    pc=lambda c,t:len(b.pieces(t,c))
    mat=sum(len(b.pieces(t,c))*v for c in(1,0) for t,v in((1,1),(2,3),(3,3),(4,5),(5,9)))
    ks=[]
    for c in(True,False):
        k=b.king(c);sh=sum(1 for sq in b.attacks(k) if (p:=b.piece_at(sq)) and p.piece_type==1 and p.color==c);ks.append(sh)
    return {'material':mat,'pawns':pc(1,1)+pc(0,1),'shield_w':ks[0],'shield_b':ks[1],'queens':pc(1,5)+pc(0,5),'minors':sum(pc(c,t) for c in(1,0) for t in(2,3)),'in_check':b.is_check()}
out=open(H/'mid-sep.jsonl','w',encoding='utf-8')
for i,r in enumerate(rows):
    b=chess.Board(r['fen']);d={'fen':r['fen'],'res':r['res'],'move_no':r['move_no'],'turn':b.turn}
    for n in(1,2500,5000,10000,25000,64000):d[f'a{n}']=V(a,b,n)
    d['sf8k']=V(s,b,8000);d['sf64k']=V(s,b,64000);d.update(feat(b))
    out.write(json.dumps(d)+'\n');out.flush()
a.quit();s.quit();print('done')
