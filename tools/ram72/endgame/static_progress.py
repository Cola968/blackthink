"""Independent static NNUE progress diagnostic on actual G3 trajectories, no training."""
import argparse,collections,hashlib,json,re,statistics,subprocess
from pathlib import Path
import chess
from targeted import gate_read
from verify_night_selfplay import orbit,sha,require
class Eval:
 def __init__(self,exe,net):
  self.p=subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1);self.send('uci');self.until('uciok');self.send('setoption name EvalFile value '+str(net));self.send('setoption name Threads value 1');self.send('isready');self.until('readyok')
 def send(self,s):self.p.stdin.write(s+'\n');self.p.stdin.flush()
 def until(self,flag):
  lines=[]
  while True:
   s=self.p.stdout.readline();require(bool(s),'engine ended');s=s.strip();lines.append(s)
   if s==flag:return lines
 def score(self,b):
  self.send('position fen '+b.fen());self.send('eval');self.send('isready');lines=self.until('readyok');m=[re.fullmatch(r'info string eval (-?\d+) \(side to move, NNUE\)',l) for l in lines];m=[x for x in m if x];require(len(m)==1,'NNUE eval receipt missing');return int(m[0][1])
 def close(self):self.send('quit');self.p.wait(timeout=10)
def corner_dist(b,at):
 bs=list(b.pieces(chess.BISHOP,at)); k=b.king(not at)
 if len(bs)!=1 or k is None:return None
 light=bool(chess.BB_SQUARES[bs[0]]&chess.BB_LIGHT_SQUARES);corners=[x for x in (chess.A1,chess.A8,chess.H1,chess.H8) if bool(chess.BB_SQUARES[x]&chess.BB_LIGHT_SQUARES)==light];return min(chess.square_distance(k,c) for c in corners)
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--depth',required=True);p.add_argument('--out',required=True);a=p.parse_args();root=Path(a.root).resolve();folder=Path(a.depth);r=json.loads((folder/'receipt.json').read_text());ledger=folder/'games.jsonl';require(r['ledger_sha']==sha(ledger),'ledger changed');exe,net,_=gate_read(root/'quarantine-gate.json');evalr=Eval(exe,net);stats=collections.defaultdict(collections.Counter);examples=[]
 try:
  for line in ledger.open():
   g=json.loads(line)
   if g['budget'] not in (10000,200000) or g['start_wdl']!=2:continue
   b=chess.Board(g['start']);at=g['attacker'];chosen=[]
   for i,q in enumerate(g['moves']):
    if b.turn==at and q['wdl_attacker']==2 and q['dtz_attacker'] is not None and q['dtz_attacker']>0:chosen.append((i,b.copy(stack=False),q))
    b.push(b.parse_uci(q['uci']))
   if len(chosen)>16:chosen=[chosen[i*(len(chosen)-1)//15] for i in range(16)]
   z=stats[(g['name'],g['budget'])];z['games']+=1; last=None
   for i,b,q in chosen:
    cp=evalr.score(b);d=q['dtz_attacker'];corner=corner_dist(b,at) if g['name']=='KBN-K' else None;mat=tuple(sorted(p.symbol() for p in b.piece_map().values()));x=(i,cp,d,corner,mat,b.halfmove_clock);z['positions']+=1;z['static_cp_sum']+=cp
    if last is not None and x[4]==last[4] and x[5]-last[5]==x[0]-last[0]:
     delta=cp-last[1];prog=last[2]-d;z['same_material_no_zeroing_pairs']+=1
     if prog>0:z['dtz_improved']+=1;z['improved_static_up']+=delta>0;z['improved_static_non_up']+=delta<=0;z['improved_delta_cp_sum']+=delta
     elif prog<0:z['dtz_regressed']+=1;z['regressed_static_up']+=delta>0;z['regressed_delta_cp_sum']+=delta
     else:z['dtz_unchanged']+=1
     if corner is not None and last[3] is not None and corner<last[3]:z['corner_progress']+=1;z['corner_progress_static_up']+=delta>0
     if prog<0 and delta>20 and len(examples)<40:examples.append({'class':g['name'],'budget':g['budget'],'start_id':g['start_id'],'ply':i,'static_delta_cp':delta,'dtz_regression':-prog,'key_sha':hashlib.sha256(orbit(b)).hexdigest()})
    last=x
 finally:evalr.close()
 report={'status':'DIAGNOSTIC_ONLY','source_ledger_sha':sha(ledger),'stats':{f'{k[0]}:{k[1]}':dict(z) for k,z in stats.items()},'examples':examples,'warning':'DTZ is distance to zeroing, not DTM; within same material/no zeroing changes only; correlation with raw NNUE score, not causal proof. Side to move is attacker; no oracle training labels.'};Path(a.out).write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report['stats'],indent=2))
if __name__=='__main__':main()
