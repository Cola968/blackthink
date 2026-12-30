"""Frozen EVAL-only passer/rook promotion diagnostic, run only after explicit root grant."""
import argparse,collections,hashlib,json,logging,time
from pathlib import Path
import chess,chess.engine
from verify_night_selfplay import sha,orbit,require
from produce_night_selfplay import telemetry
D=Path(__file__).parent.resolve();H=D.parent.parent/'night/handover-g3';M=D/'diagnostic-manifest.json'
MANIFEST_SHA='28bb9b308ac3f11fcb02a49098e254711859c4634a900e303c72205f0f152a0d'
ENGINE_SHA='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa'
NETWORK_SHA='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);ap.add_argument('--after-reply',action='store_true');ap.add_argument('--confirmed-root-grant',required=True);a=ap.parse_args()
 require(a.confirmed_root_grant=='PASSER_DIAGNOSTIC_AFTER_V2_BOUNDARY','explicit root grant required')
 require(sha(M)==MANIFEST_SHA,'manifest changed');m=json.loads(M.read_text());cfg=json.loads((H/'quarantine-gate-op3700.json').read_text())
 exe=H/cfg['engine']['path'];net=H/cfg['network']['path'];require(sha(exe)==ENGINE_SHA and sha(net)==NETWORK_SHA,'engine/net SHA mismatch')
 out=Path(a.out);out.mkdir(exist_ok=False);logging.basicConfig(filename=out/'uci.log',filemode='w',level=logging.DEBUG)
 keys=set();start=time.monotonic();total_nodes=0;rows=[]
 def query(b,n,move,case,label):
  nonlocal total_nodes
  require(time.monotonic()-start<210 and total_nodes<35_000_000,'bounded diagnostic deadline/nodes')
  with chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=20) as e:
   e.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
   t=time.monotonic();r=e.play(b,chess.engine.Limit(nodes=n),root_moves=None if move is None else [chess.Move.from_uci(move)],info=chess.engine.INFO_ALL);elapsed=time.monotonic()-t
   nactual,cp,dep,aligned=telemetry(r.info,r.move,n);require(r.move in b.legal_moves and (move is None or r.move.uci()==move),'illegal/bad forced move');total_nodes+=nactual
   score=r.info.get('score');s=score.pov(b.turn) if score is not None else None
   # Only final reported iteration score may disagree with played PV on abort.
   info_score={'kind':'mate' if s and s.is_mate() else 'cp','value':s.mate() if s and s.is_mate() else s.score() if s else None}
   pv=r.info.get('pv',[]);q=b.copy();keys.add(orbit(b).hex())
   for z in pv:
    require(z in q.legal_moves,'illegal PV');q.push(z);keys.add(orbit(q).hex())
   q=b.copy();q.push(r.move);keys.add(orbit(q).hex())
   require(b.turn==(case['g3_color']=='W'),'wrong perspective')
   row=dict(case=case['idx'],label=label,budget=n,nodes=nactual,root_move=move or 'free',played=r.move.uci(),depth=dep,aligned=aligned,telemetry_cp_g3=cp,telemetry_score_kind='mate' if abs(cp)>=31900 else 'cp',uci_reported_score=info_score,pv=[z.uci() for z in pv],pv_first_matches_played=bool(pv and pv[0]==r.move),elapsed=elapsed,root_fen=b.fen(),child_fen=q.fen())
   return row
 for family in ('passer_loss','passer_draw_control'):
  for case in m[family]:
   b=chess.Board()
   for u in case['history']:
    require(b.outcome(claim_draw=False) is None,'history past terminal');b.push_uci(u)
   require(b.fen()==case['root_fen'] and orbit(b).hex()==case['root_orbit'],'root mismatch')
   actual=b.parse_uci(case['actual_g3_move']);require(actual in b.legal_moves,'historical move illegal')
   for n in (20000,200000,1000000):
    for forced in (None,case['actual_g3_move']):
     row=query(b,n,forced,case,'root_'+family);rows.append(row)
     with (out/'queries.jsonl').open('a') as f:f.write(json.dumps(row,separators=(',',':'))+'\n')
   if a.after_reply:
    q=b.copy();q.push(actual);reply=q.parse_uci(case['actual_opponent_reply']);require(reply in q.legal_moves,'historical reply illegal');q.push(reply)
    require(q.fen()==case['onset_fen'] and orbit(q).hex()==case['onset_orbit'],'onset mismatch')
    row=query(q,200000,None,case,'after_actual_reply_'+family);rows.append(row)
    with (out/'queries.jsonl').open('a') as f:f.write(json.dumps(row,separators=(',',':'))+'\n')
   print('DONE',case['idx'],flush=True)
 # All observed legal PV keys plus actual root/played child keys EVAL_ONLY.
 (out/'eval-only-orbits.hex').write_text(''.join(k+'\n' for k in sorted(keys)))
 receipt=dict(scope='EVAL_ONLY',manifest_sha=MANIFEST_SHA,engine_sha=ENGINE_SHA,network_sha=NETWORK_SHA,expected_queries=72+(12 if a.after_reply else 0),queries=len(rows),actual_nodes=total_nodes,aligned=sum(x['aligned'] for x in rows),wall_seconds=time.monotonic()-start,ledger_sha=sha(out/'queries.jsonl'),keys=len(keys),keys_sha=sha(out/'eval-only-orbits.hex'),limitations='No PGN historical PV/aborted-best alignment available; search on current own frozen G3 binary is not exact historical execution unless binary and time controls match. No inference of objectively correct move from own scores.')
 require(receipt['queries']==receipt['expected_queries'],'incomplete predeclared cohort')
 (out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');print(json.dumps(receipt))
if __name__=='__main__':main()
