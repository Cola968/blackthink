"""H2 test: does A8F (8k nodes) judge the middlegame positions of games it later LOSES more favourably than Stockfish (8k nodes)? Positions: candidate to move, move 12-24,
from scan-a8f-{sonnet,opus,fable}. Compare per-position score diff (A8F - SF, cp, side-to-move POV, capped +-1000) for lost vs drawn games. Single core, fixed nodes."""
import json,random,chess,chess.engine,statistics as S
from pathlib import Path
H=Path(__file__).parent;W=H.parents[1];C=lambda x:max(-1000,min(1000,x))
exe=str(W/'n51-night-2026-12-12/n6pilot/rc-package1/package/blackthink.exe');net=str(W/'gen2-run/champions/h512-a8f.bnn')
if not Path(net).exists(): net=str(W/'gen2-run/h512-a8f.bnn')
e=chess.engine.SimpleEngine.popen_uci(exe);e.configure({'EvalFile':net,'Threads':1,'Hash':64,'Move Overhead':0})
R=[]
for opp in('sonnet-5.5','opus-5.5','fable-5.2'):
    for l in (H/f'scan-a8f-{opp}.jsonl').open(encoding='utf-8') if (H/f'scan-a8f-{opp}.jsonl').exists() else __import__('gzip').open(H.parents[1]/'bt-nr/docs/V0.5/artifacts/n6-a8f-analysis'/f'scan-a8f-{opp}.jsonl.gz','rt',encoding='utf-8'):
        r=json.loads(l)
        if 12<=r['move_no']<=24 and r['res'] in(0,0.5):R.append(r)
random.seed(1);L=[r for r in R if r['res']==0];D=[r for r in R if r['res']==0.5]
L=random.sample(L,min(300,len(L)));D=random.sample(D,min(300,len(D)))
def diffs(rows):
    out=[]
    for r in rows:
        b=chess.Board(r['fen']);i=e.analyse(b,chess.engine.Limit(nodes=8000));s=C(i['score'].pov(b.turn).score(mate_score=10000));out.append((s,C(r['eval_before'])))
    return out
res={}
for n,rows in(('lost',L),('drawn',D)):
    d=diffs(rows);df=[a-b for a,b in d]
    res[n]={'n':len(d),'mean_diff_A8F_minus_SF':round(S.mean(df),1),'median_diff':S.median(df),'mean_A8F':round(S.mean(a for a,b in d),1),'mean_SF':round(S.mean(b for a,b in d),1),'share_A8F_over_SF_by_50':round(sum(x>50 for x in df)/len(df),3)}
e.quit();print(json.dumps(res,indent=1));(H/'calib-eval.json').write_text(json.dumps(res,indent=1))
