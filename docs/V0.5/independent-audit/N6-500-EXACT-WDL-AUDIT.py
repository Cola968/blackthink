import sys,json,collections
from pathlib import Path
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent))
import chess,chess.syzygy

def sign(v):return (v>0)-(v<0)
# WDL5 with a reset 50-move clock. For non-zero clocks this is theoretical,
# not proof of game result under the actual history. Exclude forced moves.
with chess.syzygy.open_tablebase(str(P.parent/'endgame-fix/tables')) as tb:
 counts=collections.Counter();out=[]
 for l in open(P/'audit-screen.jsonl'):
  x=json.loads(l)
  if x['forced']:continue
  b=chess.Board(x['fen']);arm=x['arm']
  if chess.popcount(b.occupied)>4:continue
  counts[(arm,'four_or_fewer')]+=1
  try:root=tb.probe_wdl(b)
  except KeyError:continue
  halfmove=b.halfmove_clock
  b.push_uci(x['move'])
  try:played=-tb.probe_wdl(b)
  except KeyError:continue
  counts[(arm,'covered')]+=1
  if root>played:
   r=dict(id=x['id'],arm=arm,ply=x['ply'],fen=x['fen'],move=x['move'],root_wdl5=root,played_wdl5=played,halfmove=halfmove,child_halfmove=b.halfmove_clock,sign_drop=sign(root)>sign(played))
   out.append(r);counts[(arm,'wdl5_drop')]+=1;counts[(arm,'sign_drop')]+=int(r['sign_drop'])
 print(json.dumps({'counts':{f'{k[0]}:{k[1]}':v for k,v in counts.items()},'drops':out},indent=2))
