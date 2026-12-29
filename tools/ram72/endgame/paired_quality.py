"""Own paired 10k/20k label/decision stability; diagnostic only, never training."""
import argparse,collections,hashlib,json,statistics,time
from pathlib import Path
import chess,chess.engine
from targeted import gate_read,GATE,OWNER
from produce_night_selfplay import telemetry,digest_hit
from verify_night_selfplay import orbit,sha,require

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--pilot',required=True);p.add_argument('--out',required=True);a=p.parse_args();root=Path(a.root).resolve();pilot=Path(a.pilot);out=Path(a.out);require(not out.exists(),'already exists');exe,net,dig=gate_read(root/'quarantine-gate.json')
 by=collections.defaultdict(list); seen=set()
 for d in ('n10000','n20000'):
  rec=json.loads((pilot/d/'receipt.json').read_text());ledger=pilot/d/'games.jsonl';require(rec['owner']==OWNER and rec['gate_sha']==GATE and rec['ledger_sha']==sha(ledger),'receipt mismatch')
  for line in ledger.open():
   g=json.loads(line); b=chess.Board(g['start']); options=[]
   if g['reason']!='terminal':continue
   for m in g['moves']:
    mv=b.parse_uci(m['uci']);k=orbit(b)
    if m['aligned'] and m['nodes']>=g['budget'] and abs(m['cp'])<4000 and not b.is_check() and not b.is_capture(mv) and mv.promotion is None and b.halfmove_clock<80 and not digest_hit(b,dig) and k not in seen:
     options.append((hashlib.sha256(k+str(g['seed']).encode()).hexdigest(),k,b.copy(stack=True)))
    b.push(mv)
   if options:
    rank,k,board=min(options,key=lambda x:x[0]);seen.add(k);by[g['class_name']].append((rank,board))
 rows=[]; t=time.monotonic()
 with chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=10) as eng:
  eng.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
  for cla,items in sorted(by.items()):
   for idx,(_,board) in enumerate(sorted(items,key=lambda q:q[0])[:12]):
    row={'class':cla,'keysha256':hashlib.sha256(orbit(board)).hexdigest()};require(not digest_hit(board,dig),'known protected')
    for budget in (10000,20000):
     r=eng.play(board,chess.engine.Limit(nodes=budget),game=f'quality-{cla}-{idx}-{budget}',info=chess.engine.INFO_ALL);require(r.move in board.legal_moves,'invalid quality move');n,cp,dep,al=telemetry(r.info,r.move,budget);row[str(budget)]={'n':n,'cp':cp,'depth':dep,'aligned':al,'move':r.move.uci()}
    rows.append(row)
 stats={}
 for cla in sorted(by):
  x=[r for r in rows if r['class']==cla];eligible=[r for r in x if all(r[str(n)]['aligned'] and r[str(n)]['n']>=n and abs(r[str(n)]['cp'])<4000 for n in (10000,20000))]
  stats[cla]={'pairs':len(x),'eligible':len(eligible),'same_move':sum(r['10000']['move']==r['20000']['move'] for r in eligible),'sign_flip':sum(r['10000']['cp']*r['20000']['cp']<0 for r in eligible),'MAE_cp':statistics.mean(abs(r['10000']['cp']-r['20000']['cp']) for r in eligible) if eligible else None}
 report={'status':'DIAGNOSTIC_QUARANTINE_ONLY_NO_TRAINING','owner':OWNER,'pairs':len(rows),'class_stats':stats,'native_nodes':sum(r[str(n)]['n'] for r in rows for n in (10000,20000)),'wall_seconds':time.monotonic()-t,'source_sha':sha(__file__),'rows':rows};out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
