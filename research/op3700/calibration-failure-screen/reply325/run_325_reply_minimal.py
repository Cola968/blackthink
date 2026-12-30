"""Frozen #325 minimal Black reply diagnostic, no execution until explicit root grant."""
import argparse,json,logging,re,subprocess,time
from pathlib import Path
import chess,chess.engine
from verify_night_selfplay import sha,orbit,require
from produce_night_selfplay import telemetry
D=Path(__file__).parent.resolve();H=D.parent.parent/'night/handover-g3';M=D/'diagnostic-manifest.json'
MANIFEST_SHA='28bb9b308ac3f11fcb02a49098e254711859c4634a900e303c72205f0f152a0d'
ENGINE_SHA='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa'
NETWORK_SHA='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);ap.add_argument('--confirmed-root-grant',required=True);a=ap.parse_args()
 require(a.confirmed_root_grant=='325_REPLY_DIAGNOSTIC_AFTER_ROOT_APPROVAL','explicit root grant required')
 require(sha(M)==MANIFEST_SHA,'manifest changed');c=json.loads(M.read_text())['passer_loss'][0];require(c['idx']==325 and c['actual_g3_move']=='g7g8q' and c['actual_opponent_reply']=='c8g8','wrong case')
 cfg=json.loads((H/'quarantine-gate-op3700.json').read_text());exe=H/cfg['engine']['path'];net=H/cfg['network']['path'];require(sha(exe)==ENGINE_SHA and sha(net)==NETWORK_SHA,'engine/net SHA mismatch')
 out=Path(a.out);out.mkdir(exist_ok=False);logging.basicConfig(filename=out/'uci.log',filemode='w',level=logging.DEBUG)
 b=chess.Board()
 for u in c['history']:b.push_uci(u)
 require(b.fen()==c['root_fen'] and b.turn,'root mismatch')
 root=b.copy();b.push_uci('g7g8q');require(not b.turn and b.parse_uci('c8g8') in b.legal_moves,'reply not legal')
 after=b.copy();after.push_uci('c8g8');require(after.fen()==c['onset_fen'] and after.turn,'onset mismatch')
 recapture=after.copy();recapture.push_uci('h7g8q')
 keys={orbit(q).hex() for q in (root,b,after,recapture)};rows=[];start=time.monotonic()
 for n in (20000,200000,1000000):
  for forced in (None,'c8g8'):
   with chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=20) as e:
    e.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
    t=time.monotonic();r=e.play(b,chess.engine.Limit(nodes=n),root_moves=None if forced is None else [chess.Move.from_uci(forced)],info=chess.engine.INFO_ALL);elapsed=time.monotonic()-t
    actual,cp,dep,aligned=telemetry(r.info,r.move,n);require(r.move in b.legal_moves and (forced is None or r.move.uci()==forced),'illegal forced reply')
    q=b.copy();pv=r.info.get('pv',[])
    for z in pv:require(z in q.legal_moves,'illegal PV');q.push(z);keys.add(orbit(q).hex())
    q=b.copy();q.push(r.move);keys.add(orbit(q).hex())
    rows.append(dict(budget=n,forced=forced or 'free',actual_nodes=actual,score_black_stm=cp,score_white_g3=-cp,score_kind='mate' if abs(cp)>=31900 else 'cp',depth=dep,aligned=aligned,played=r.move.uci(),pv=[z.uci() for z in pv],elapsed=elapsed))
 # Read existing UCI static eval / SEE diagnostic, separate from search. No mutation.
 static=[]
 for label,q,moves in [('pre_promotion',root,['g7g8q','h7h8q']),('after_promotion',b,['c8g8']+sorted({r['played'] for r in rows if r['played']!='c8g8'})),('after_capture',after,['h7g8q']),('after_recapture',recapture,[])]:
  require(all(q.parse_uci(u) in q.legal_moves for u in moves),'SEE move invalid')
  cmd='uci\nsetoption name EvalFile value '+str(net)+'\nisready\nposition startpos moves '+' '.join(z.uci() for z in q.move_stack)+'\neval\n'+''.join('see '+u+'\n' for u in moves)+'quit\n'
  t=subprocess.run([str(exe)],input=cmd,text=True,capture_output=True,timeout=10);require(t.returncode==0,'SEE/eval failed')
  (out/(label+'.uci.txt')).write_text(t.stdout)
  ev=re.search(r'info string eval (-?\d+) \(side to move, NNUE(?:\+classical)?\)',t.stdout);cl=re.search(r'info string eval classical (-?\d+)',t.stdout);see=re.findall(r'info string see (-?\d+)',t.stdout);require(ev and cl and len(see)==len(moves),'SEE/eval telemetry mismatch')
  static.append(dict(label=label,fen=q.fen(),stm='W' if q.turn else 'B',nnue_stm=int(ev[1]),classical_stm=int(cl[1]),see={u:int(v) for u,v in zip(moves,see)}))
 (out/'eval-only-orbits.hex').write_text(''.join(k+'\n' for k in sorted(keys)))
 receipt=dict(scope='EVAL_ONLY',manifest_sha=MANIFEST_SHA,engine_sha=ENGINE_SHA,network_sha=NETWORK_SHA,queries=len(rows),actual_nodes=sum(r['actual_nodes'] for r in rows),wall_seconds=time.monotonic()-start,keys=len(keys),keys_sha=sha(out/'eval-only-orbits.hex'),root_fen=b.fen(),after_capture=after.fen(),rows=rows,static=static,limitations='Restricted moves alter search tree; own static SEE/NNUE and search scores are diagnostics, not objective game-theoretic labels. No original UCI PV/abort provenance.')
 (out/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print(json.dumps(receipt))
if __name__=='__main__':main()
