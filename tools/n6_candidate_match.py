#!/usr/bin/env python3
"""Small paired fixed-node selfplay smoke test; not a time-control SPRT."""
import argparse, concurrent.futures, json, math, random, threading
from pathlib import Path
import chess
from n6_candidate_screen import UCI, NET_SHA, sha
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--engine',required=True);p.add_argument('--net',required=True)
 p.add_argument('--openings',required=True);p.add_argument('--candidate',required=True);p.add_argument('--baseline',default='{}')
 p.add_argument('--output',required=True);p.add_argument('--nodes',type=int,default=25000)
 p.add_argument('--workers',type=int,default=6);p.add_argument('--max-plies',type=int,default=360)
 a=p.parse_args()
 assert sha(a.net)==NET_SHA
 candidate=json.loads(a.candidate);base=json.loads(a.baseline)
 openings=json.load(open(a.openings))
 tasks=[(i,opening,white) for i,opening in enumerate(openings) for white in (True,False)]
 random.Random(20261215).shuffle(tasks)
 common={'Threads':1,'Hash':128,'Move Overhead':0,'OwnBook':'false','EvalFile':str(Path(a.net).resolve()),'RootTrace':0,'BadCaptOrder':0}
 lock=threading.Lock();count=0
 with open(a.output,'x') as out, concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
  def game(task):
   nonlocal count
   i,opening,white=task;board=chess.Board();moves=opening.split();engines={};err=None;reason=None;result='*'
   for m in moves:board.push_uci(m)
   try:
    for side in (True,False):engines[side]=UCI(a.engine,{**common,**(candidate if side==white else base)},net=True)
    for e in engines.values():e.send('ucinewgame');e.send('isready');e.until('readyok')
    while len(moves)<a.max_plies:
     o=board.outcome(claim_draw=True)
     if o is not None:result=o.result();reason=o.termination.name;break
     e=engines[board.turn];e.send('position startpos moves '+' '.join(moves));e.send(f'go nodes {a.nodes}');m=e.until('bestmove ')[-1].split()[1]
     board.push_uci(m);moves.append(m)
    if result=='*' and reason is None:reason='ply_cap_unscored'
   except Exception as e:err=str(e);reason='engine_or_harness_error'
   finally:
    for e in engines.values():e.close()
   score=None if result=='*' else .5 if result=='1/2-1/2' else int((result=='1-0')==white)
   r=dict(opening=i,candidate_white=white,result=result,score=score,reason=reason,error=err,plies=len(moves),moves=moves,nodes=a.nodes)
   with lock:
    out.write(json.dumps(r)+'\n');out.flush();count+=1;print(count,len(tasks),i,white,result,reason,flush=True)
  list(pool.map(game,tasks))
if __name__=='__main__':main()
