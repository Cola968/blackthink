"""Re-search actual WDL2-loss decisions, independently referenced; not training data."""
import argparse,collections,hashlib,json,time
from pathlib import Path
import chess,chess.engine
from diagnose import oracle_open,oracle,BUDGETS,TOGGLES,configure
from targeted import gate_read
from verify_night_selfplay import sha,orbit,require
from produce_night_selfplay import telemetry

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--oracle',required=True);p.add_argument('--depth',required=True);p.add_argument('--diag',required=True);p.add_argument('--out',required=True);a=p.parse_args();root=Path(a.root).resolve();folder=Path(a.depth);rr=json.loads((folder/'receipt.json').read_text());ledger=folder/'games.jsonl';require(rr['ledger_sha']==sha(ledger),'ledger hash');exe,net,_=gate_read(root/'quarantine-gate.json');tb=oracle_open(Path(a.oracle));cases=[];seen=set();rows=[];summary=collections.defaultdict(collections.Counter)
 for l in ledger.open():
  g=json.loads(l)
  if g['lost_theoretical_win'] is None:continue
  k=g['lost_theoretical_win']['ply']-1
  if k<0 or k>=len(g['moves']):continue
  b=chess.Board(g['start']);at=g['attacker'];
  for q in g['moves'][:k]:b.push(b.parse_uci(q['uci']))
  w,d=oracle(tb,b,at);mv=b.parse_uci(g['moves'][k]['uci']);after=b.copy();after.push(mv);ww,dd=oracle(tb,after,at)
  if w!=2 or ww is None or ww>=2:continue
  identity=(orbit(b),b.halfmove_clock,g['budget']);
  if identity in seen:continue
  seen.add(identity);cases.append((g,b,mv,k,ww))
 try:
  with chess.engine.SimpleEngine.popen_uci([a.diag],timeout=30) as engine:
   configure(engine,net,'OFF')
   for i,(g,b,mv,k,ww) in enumerate(cases):
    at=g['attacker'];pres=[];missing=0
    for move in b.legal_moves:
     after=b.copy();after.push(move);val,_=oracle(tb,after,at)
     if val is None:missing+=1
     elif val==2:pres.append(move.uci())
    if b.turn!=at or not pres or missing:continue
    case={'case':i,'class':g['name'],'source_start':g['start_id'],'original_budget':g['budget'],'ply':k,'actual_losing_move':mv.uci(),'after_wdl':ww,'preserving_moves':len(pres),'legal_moves':b.legal_moves.count(),'halfmove':b.halfmove_clock,'key_sha':hashlib.sha256(orbit(b)).hexdigest(),'tests':[]}
    for variant,budget in [('BASE',n) for n in BUDGETS]+[(v,g['budget']) for v in TOGGLES]:
     engine.configure({v:int(v==variant) for v in TOGGLES});t=time.monotonic();q=engine.play(b,chess.engine.Limit(nodes=budget),game=f'critical-{i}-{variant}-{budget}',info=chess.engine.INFO_ALL);dt=time.monotonic()-t;require(q.move in b.legal_moves,'illegal');n,cp,dep,al=telemetry(q.info,q.move,budget);after=b.copy();after.push(q.move);val,_=oracle(tb,after,at);z=summary[f'{variant}:{budget}'];z['cases']+=1;z['preserved']+=val==2;z['reproduced_original_move']+=q.move==mv;z['nodes']+=n;z['search_ms']+=round(dt*1000);case['tests'].append({'variant':variant,'budget':budget,'move':q.move.uci(),'wdl':val,'nodes':n,'score':cp,'depth':dep,'aligned':al})
    rows.append(case)
 finally:tb.close()
 report={'status':'DIAGNOSTIC_ONLY','source_ledger_sha':sha(ledger),'cases':len(rows),'summary':{k:dict(z) for k,z in summary.items()},'rows':rows,'limits':'Re-search uses full position history but fresh TT and learned history; does not establish exact original in-game causality if it fails to reproduce move. Oracle outcome never a train label.'};Path(a.out).write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps({'cases':len(rows),'summary':report['summary']},indent=2))
if __name__=='__main__':main()
