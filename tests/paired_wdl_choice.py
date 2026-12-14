import os,sys,json,random,re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).parent.parent.resolve();sys.path.insert(0,str(P.parent));from anchor_match import UCI as BaseUCI,bt_opts
class UCI(BaseUCI):
 def until(self,t,timeout):return super().until(t,max(60,timeout))
import chess,chess.syzygy
opts={**bt_opts,'TM07':0,'Threads':1,'Hash':64}
rng=random.Random(606014);cases=[]
with chess.syzygy.open_tablebase(str(P/'tables')) as tb:
 for _ in range(60000):
  mat=rng.choice(['KPPk','KRPk','KNPk','KBPk','KQPk','KQkp','KPkq','KQkr','KPPkr','KPPkp','KQkpp'])
  b=chess.Board.empty()
  for sq,sym in zip(rng.sample(range(64),len(mat)),mat):b.set_piece_at(sq,chess.Piece.from_symbol(sym))
  b.turn=rng.choice([True,False])
  if not b.is_valid() or b.is_game_over():continue
  options={}
  for m in list(b.legal_moves):
   if not b.is_zeroing(m):continue
   child=b.copy();child.push(m)
   if child.is_checkmate():v=1
   elif child.is_stalemate() or child.is_insufficient_material():v=0
   else:
    try:w=tb.probe_wdl(child)
    except KeyError:continue
    v=-1 if w==2 else 1 if w==-2 else 0
   options[m.uci()]=v
  if len(set(options.values()))<2:continue
  cases.append({'fen':b.fen(),'options':options,'best_wdl':max(options.values())})
  if len(cases)==60:break
assert len(cases)==60,len(cases)
(P/"wdl-choice-input.json").write_text(json.dumps(cases,indent=2))
def run(e,c):
 e.send('ucinewgame');e.send('position fen '+c['fen']);e.send('go nodes 25000 searchmoves '+' '.join(c['options']))
 ls=e.until('bestmove',120);inf=[l for l in ls if l.startswith('info depth ')][-1];m=ls[-1].split()[1]
 return {'move':m,'wdl':c['options'][m],'correct':c['options'][m]==c['best_wdl'],'info':inf}
def worker(i):
 base=UCI(P.parent/'night-matches/engine-rc',opts,True);cand=UCI(P/'engine-tb',opts,True)
 try:
  cand.send('setoption name SyzygyPath value '+str(P/'tables'));cand.send('isready');cand.until('readyok',30)
  out=[]
  for c in cases[i::2]:
   row=dict(c,base=run(base,c),tb=run(cand,c));out.append(row)
   print(json.dumps({"progress":i,"base_correct":row["base"]["correct"],"tb_correct":row["tb"]["correct"]}),flush=True)
  return out
 finally:base.close();cand.close()
with ThreadPoolExecutor(max_workers=2)as e:results=[r for rs in e.map(worker,range(2))for r in rs]
(P/'wdl-choice.json').write_text(json.dumps(results,indent=2))
print(json.dumps({'total':len(results),'base_correct':sum(r['base']['correct'] for r in results),'tb_correct':sum(r['tb']['correct']for r in results),'saved':sum(not r['base']['correct'] and r['tb']['correct']for r in results),'regressed':sum(r['base']['correct'] and not r['tb']['correct']for r in results)}))
