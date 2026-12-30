"""Frozen own G3 vs final SEE diagnostics only; explicit root lease."""
import argparse,hashlib,json,logging,time,re
from pathlib import Path
import chess,chess.engine
from verify_night_selfplay import sha,orbit,require
from produce_night_selfplay import telemetry
D=Path(__file__).parent.resolve();P=D.parent;H=P.parent.parent/'night/handover-g3'
M=D/'manifest.json'; M_SHA='ec37a8fde7a654e34d3af831e6c274c48b27d1fa345437b4cf7fe753bd2cf1bc'
AP=argparse.ArgumentParser();AP.add_argument('--out',required=True);AP.add_argument('--grant',required=True);a=AP.parse_args()
require(a.grant=='QUIET_FINAL_SEE_CPU7_180S','root grant required');require(sha(M)==M_SHA,'manifest changed')
m=json.loads(M.read_text());e={'BASE':P/'see-promotion-fix/blackthink-see-base','SEE_FINAL':P/'see-discovered-check-fix/blackthink-see-discovery'};net=H/'g3-e04.bnn'
for k,v in e.items():require(sha(v)==m['binary'][k],'bad binary '+k)
require(sha(net)==m['binary']['network'],'bad network')
out=Path(a.out);out.mkdir(exist_ok=False);logging.basicConfig(filename=out/'uci.log',level=logging.DEBUG)
keys=set();rows=[];total=0;started=time.monotonic();err=None
def append(file,data):
 with (out/file).open('a') as f:f.write(json.dumps(data,separators=(',',':'))+'\n')
def mark(b):
 k=orbit(b).hex()
 if k not in keys:
  keys.add(k)
  with (out/'eval-incremental.hex').open('a') as f:f.write(k+'\n')
def score_json(s,turn,g3):
 if s is None:return None
 stm=s.pov(turn);own=s.pov(g3)
 return {'kind':'mate' if stm.is_mate() else 'cp','stm':stm.mate() if stm.is_mate() else stm.score(),'g3':own.mate() if own.is_mate() else own.score()}
def query(c,b,arm,n,forced,where):
 global total
 require(time.monotonic()-started<165 and total+n<=54_000_000,'safety cap')
 g3=c['g3_color']=='W';mark(b);fm=b.parse_uci(forced) if forced else None
 with chess.engine.SimpleEngine.popen_uci([str(e[arm])],timeout=12) as eng:
  eng.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
  t=time.monotonic();pvcount=0
  with eng.analysis(b,chess.engine.Limit(nodes=n),root_moves=[fm] if fm else None,info=chess.engine.INFO_ALL) as an:
   for info in an:
    if 'pv' in info:
     q=b.copy();pv=info['pv']
     for z in pv:
      require(z in q.legal_moves,'illegal PV');q.push(z);mark(q)
     append('iterations.jsonl',dict(case=c['idx'],arm=arm,where=where,budget=n,forced=forced,depth=info.get('depth'),nodes=info.get('nodes'),score=score_json(info.get('score'),b.turn,g3),pv=[z.uci() for z in pv]))
     pvcount+=1
   best=an.wait().move; info=an.info.copy()
  elapsed=time.monotonic()-t
  nactual,cp,dep,aligned=telemetry(info,best,n);total+=nactual
  require(total<=54_000_000,'actual node cap');require(best in b.legal_moves and (not fm or best==fm),'bad played move')
  q=b.copy();q.push(best);mark(q)
  pv=info.get('pv',[])
  row=dict(case=c['idx'],family=c['family'],arm=arm,where=where,budget=n,forced=forced or 'free',played=best.uci(),nodes=nactual,cp_stm=cp,cp_g3=cp if b.turn==g3 else -cp,depth=dep,aligned=aligned,score=score_json(info.get('score'),b.turn,g3),pv=[z.uci() for z in pv],pv_first_matches_played=bool(pv and pv[0]==best),root_fen=b.fen(),child_fen=q.fen(),elapsed=elapsed,iterations=pvcount)
  append('queries.jsonl',row);rows.append(row)
try:
 for i,c in enumerate(m['cases']):
  b=chess.Board();mark(b)
  for u in c['history']:
   require(b.outcome(claim_draw=False) is None,'history past terminal');b.push_uci(u);mark(b)
  require(b.fen()==c['root_fen'] and orbit(b).hex()==c['root_orbit'],'root mismatch')
  ch=b.copy();ch.push_uci(c['actual_g3_move']);mark(ch);require(ch.fen()==c['child_after_actual_fen'],'child mismatch')
  q=ch.copy();q.push_uci(c['actual_opponent_reply']);mark(q);require(q.fen()==c['onset_fen'],'reply mismatch')
  plan=[(b,200000,None,'root'),(b,200000,c['actual_g3_move'],'root'),(b,1000000,None,'root'),(b,1000000,c['actual_g3_move'],'root'),(ch,200000,None,'opponent_child'),(ch,200000,c['actual_opponent_reply'],'opponent_child'),(q,200000,None,'after_reply')]
  for j,(board,n,f,w) in enumerate(plan):
   for arm in (('BASE','SEE_FINAL') if (i+j)%2==0 else ('SEE_FINAL','BASE')):query(c,board,arm,n,f,w)
  print('DONE',c['idx'],len(rows),total,time.monotonic()-started,flush=True)
except BaseException as ex:
 err=repr(ex)
finally:
 (out/'eval-only-orbits.hex').write_text(''.join(k+'\n' for k in sorted(keys)))
 receipt=dict(scope='EVAL_ONLY',manifest_sha=M_SHA,binaries=m['binary'],expected_queries=126,queries=len(rows),actual_nodes=total,aligned=sum(r['aligned'] for r in rows),pv_first_matches=sum(r['pv_first_matches_played'] for r in rows),iter_pvs=sum(r['iterations'] for r in rows),wall_seconds=time.monotonic()-started,keys=len(keys),keys_sha=sha(out/'eval-only-orbits.hex'),ledger_sha=sha(out/'queries.jsonl') if (out/'queries.jsonl').exists() else None,error=err)
 (out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');print(json.dumps(receipt),flush=True)
require(err is None and len(rows)==126,'incomplete')
