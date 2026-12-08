#!/usr/bin/env python3
"""Paired, colour-swapped fixed-node UCI match; writes JSONL + PGN + summary."""
import argparse, json, math, time
from pathlib import Path
import chess, chess.engine, chess.pgn

def opts(engine, net, hash_mb):
    cfg={"Hash":hash_mb,"EvalFile":str(net.resolve())}
    engine.configure({k:v for k,v in cfg.items() if k in engine.options})
    if "EvalFile" not in engine.options:
        raise RuntimeError("engine must support EvalFile")

def play(engines, cand_white, opening, nodes, idx, game_no):
    board=chess.Board()
    for uci in opening.split(): board.push_uci(uci)
    mapping={chess.WHITE:("candidate" if cand_white else "baseline"),chess.BLACK:("baseline" if cand_white else "candidate")}
    stat={"candidate":{"nodes":0,"nps":[],"depth":[]},"baseline":{"nodes":0,"nps":[],"depth":[]}}
    start=time.perf_counter(); game=object()
    while True:
        outcome=board.outcome(claim_draw=True)
        if outcome: break
        who=mapping[board.turn]
        res=engines[who].play(board,chess.engine.Limit(nodes=nodes),game=game,info=chess.engine.INFO_BASIC|chess.engine.INFO_SCORE)
        info=res.info
        stat[who]["nodes"]+=int(info.get("nodes",0))
        if info.get("nps") is not None: stat[who]["nps"].append(int(info["nps"]))
        if info.get("depth") is not None: stat[who]["depth"].append(int(info["depth"]))
        if res.move is None or res.move not in board.legal_moves: raise RuntimeError(f"illegal/missing move at {board.fen()}")
        board.push(res.move)
    result=outcome.result(); elapsed=time.perf_counter()-start
    white_score={"1-0":1.,"0-1":0.,"1/2-1/2":.5}[result]
    points=white_score if cand_white else 1-white_score
    g=chess.pgn.Game.from_board(board)
    g.headers.update({"Event":"Blackthink fixed-node WDL ablation","Round":f"{idx+1}.{game_no}","White":"candidate" if cand_white else "baseline","Black":"baseline" if cand_white else "candidate","Result":result,"Termination":outcome.termination.name,"NodesPerMove":str(nodes)})
    return {"pair":idx,"colour":"white" if cand_white else "black","opening":opening,"result":result,"candidate_points":points,"termination":outcome.termination.name,"plies":board.ply(),"wall_s":elapsed,"stats":stat},str(g)

def elo(score):
    s=min(max(score,1e-8),1-1e-8)
    return -400*math.log10(1/s-1)
def main():
    p=argparse.ArgumentParser(); p.add_argument('--candidate',type=Path,required=True); p.add_argument('--cand-net',type=Path,required=True); p.add_argument('--baseline',type=Path,required=True); p.add_argument('--base-net',type=Path,required=True); p.add_argument('--openings',type=Path,required=True); p.add_argument('--pairs',type=int,default=20); p.add_argument('--nodes',type=int,default=20000); p.add_argument('--hash',type=int,default=16); p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    openings=[x.strip() for x in a.openings.read_text().splitlines() if x.strip() and not x.startswith('#')]
    if len(openings)<a.pairs: raise ValueError('not enough unique openings')
    cand=chess.engine.SimpleEngine.popen_uci(str(a.candidate.resolve()),timeout=30); base=chess.engine.SimpleEngine.popen_uci(str(a.baseline.resolve()),timeout=30)
    records=[]; pgns=[]
    try:
        opts(cand,a.cand_net,a.hash); opts(base,a.base_net,a.hash)
        for i,opening in enumerate(openings[:a.pairs]):
            for k,cw in enumerate((True,False),start=1):
                cand.configure({'Clear Hash':None}); base.configure({'Clear Hash':None})
                r,g=play({'candidate':cand,'baseline':base},cw,opening,a.nodes,i,k); records.append(r); pgns.append(g)
                print(f"pair {i+1}/{a.pairs} game {k}: {r['result']} {r['termination']}",flush=True)
    finally: cand.quit(); base.quit()
    pair_scores=[sum(r['candidate_points'] for r in records[i*2:i*2+2]) for i in range(a.pairs)]
    score=sum(pair_scores)/(2*a.pairs); var=sum((x/2-score)**2 for x in pair_scores)/(a.pairs-1) if a.pairs>1 else 0
    se=math.sqrt(var/a.pairs); ci=[max(0.,score-1.96*se),min(1.,score+1.96*se)]
    w=sum(r['candidate_points']==1 for r in records); d=sum(r['candidate_points']==.5 for r in records); l=sum(r['candidate_points']==0 for r in records)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.with_suffix('.jsonl').open('w',encoding='utf-8') as f:
        for r in records:f.write(json.dumps(r,sort_keys=True)+'\n')
    with a.out.with_suffix('.pgn').open('w',encoding='utf-8') as f:f.write('\n\n'.join(pgns)+'\n')
    summary={'candidate':str(a.cand_net),'baseline':str(a.base_net),'pairs':a.pairs,'games':2*a.pairs,'nodes_per_move':a.nodes,'tc':'fixed nodes','wdl':[w,d,l],'score':score,'relative_elo':elo(score),'ci95_score':ci,'ci95_elo':[elo(ci[0]),elo(ci[1])],'forfeits':0}
    a.out.with_suffix('.summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8'); print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
