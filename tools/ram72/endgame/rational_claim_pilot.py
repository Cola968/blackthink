"""EVAL_ONLY prospective own score claim policy; not production generator.
Natural terminal first. Default NO_CLAIM; explicit RATIONAL uses a legal claim witness only
with aligned completed own score <=0. A posthoc hold rule validates complete no-claim traces.
"""
import argparse,collections,hashlib,json,random,pathlib,time,os
import chess,chess.engine,numpy as np
from targeted import gate_read
from produce_night_selfplay import prefix_moves,telemetry,digest_hit
from verify_night_selfplay import sha,phase,orbit
here=pathlib.Path(__file__).resolve().parent
r=here.parent.parent/'night';root=r/'handover-g3'
exe,net,dig=gate_read(root/'quarantine-gate.json')
def freeze():
 old=json.loads((here/'sample-manifest.json').read_text()); assert len(old['selected'])==1000
 a={x['gid']:x for x in old['selected']};games=[json.loads(l) for l in (here/'games-audit.jsonl').open()];rng=random.Random(202612300940);rows=[]
 for budget in (10000,20000):
  xs=[g for g in games if g['budget']==budget]
  outcomes=[('LOSER_CLAIM_ALL',[g for g in xs if g['first_loser'] is not None],None),('WINNER_CLAIM',[g for g in xs if g['actual_result']!='1/2-1/2' and g['first_any'] is not None and g['first_loser'] is None],3),('NO_CLAIM_DECISIVE',[g for g in xs if g['actual_result']!='1/2-1/2' and g['first_any'] is None],4),('AUTOMATIC_DRAW',[g for g in xs if g['actual_result']=='1/2-1/2' and g['first_any'] is not None],2)]
  for label,pool,n in outcomes:
   picks=pool if n is None else rng.sample(pool,n)
   for g in picks:rows.append({'seed':a[g['gid']]['seed'],'budget':budget,'source_gid':g['gid'],'stratum':label,'original_result':g['actual_result']})
 assert len(rows)==28
 rng.shuffle(rows)
 m={'scope':'EVAL_ONLY; enriched replay of original sample; not an independent training/evaluation source','source_manifest_sha':sha(here/'sample-manifest.json'),'source_game_audit_sha':sha(here/'games-audit.jsonl'),'source_sha':sha(__file__),'eligibility':'legal claim available, aligned completed depth>0 and score<=0; natural result precedes claim; no score threshold change after freeze','seeds':rows,'engine_sha':sha(exe),'net_sha':sha(net),'default_mode':'NO_CLAIM','comparison':'NO_CLAIM vs explicit RATIONAL, same seed/budget search options; posthoc hold only decisive NO_CLAIM with eventual loser claim availability'}
 (here/'claim-pilot-manifest.json').write_text(json.dumps(m,indent=2,sort_keys=True)+'\n');print('FROZEN',len(rows),sha(here/'claim-pilot-manifest.json'),flush=True)
def advance(b,m,rep,dup):
 irreversible=b.is_irreversible(m);b.push(m)
 if irreversible:rep=collections.Counter();dup=False
 k=b._transposition_key();rep[k]+=1;return rep,dup or rep[k]>=2
def witness(b,rep,dup):
 # Canonical legal witness: current claims first, then lexicographic announced legal move.
 if b.is_fifty_moves():return {'reason':'FIFTY_CURRENT','move':None}
 if rep[b._transposition_key()]>=3:return {'reason':'THREEFOLD_CURRENT','move':None}
 if b.halfmove_clock>=99 or dup:
  for m in sorted(b.legal_moves,key=lambda m:m.uci()):
   if b.is_irreversible(m):continue
   b.push(m);f=b.is_fifty_moves();t=rep[b._transposition_key()]>=2;b.pop()
   if f:return {'reason':'FIFTY_PROSPECTIVE','move':m.uci()}
   if t:return {'reason':'THREEFOLD_PROSPECTIVE','move':m.uci()}
 return None
def play(eng,x,mode,deadline):
 assert mode in ('NO_CLAIM','RATIONAL');seed=x['seed'];budget=x['budget'];b=chess.Board();rep=collections.Counter({b._transposition_key():1});dup=False
 prefix=prefix_moves(seed);assert prefix
 events=[];moves=[];actual=0;rng=random.Random(seed^0x9E3779B97F4A7C15);result=None;termination=None;claim=None
 for ply,uci in enumerate(prefix):
  c=witness(b,rep,dup)
  if c:events.append({'ply':ply,'side':'W' if b.turn else 'B','fen':b.fen(),'history_sha':hashlib.sha256(' '.join(prefix[:ply]).encode()).hexdigest(),**c,'prefix':True})
  rep,dup=advance(b,b.parse_uci(uci),rep,dup)
 gid=f'claim-pilot-{seed}-{mode}'
 for j in range(400):
  if time.monotonic()>deadline:termination='DEADLINE';break
  o=b.outcome(claim_draw=False)
  if o:result=o.result();termination=o.termination.name;break
  c=witness(b,rep,dup)
  q=eng.play(b,chess.engine.Limit(nodes=budget),game=gid,info=chess.engine.INFO_ALL);m=q.move;assert m in b.legal_moves
  n,cp,dep,aligned=telemetry(q.info,m,budget);actual+=n
  if c:
   assert b.can_claim_draw();ev={'ply':len(prefix)+j,'side':'W' if b.turn else 'B','fen':b.fen(),'history_sha':hashlib.sha256(' '.join(prefix+[a['uci'] for a in moves]).encode()).hexdigest(),**c,'prefix':False,'completed_score':cp,'depth':dep,'aligned':aligned,'nodes':n,'searched_move':m.uci()}
   events.append(ev)
   if mode=='RATIONAL' and dep>0 and aligned and cp<=0:
    claim=ev;result='1/2-1/2';termination='OWN_SCORE_LEGAL_CLAIM';break
  quiet=not b.is_check() and not b.is_capture(m) and m.promotion is None and b.halfmove_clock<80
  ph=phase(b);sel=(quiet and aligned and dep>0 and abs(cp)<4000 and n>=budget and ph in ('mid','end') and (ph=='end' or rng.random()<.55) and (abs(cp)<=1000 or rng.random()<.3))
  blocked=bool(sel and digest_hit(b,dig))
  moves.append({'uci':m.uci(),'cp':cp,'nodes':n,'depth':dep,'aligned':aligned,'sel':bool(sel and not blocked),'phase':ph})
  rep,dup=advance(b,m,rep,dup)
 else:termination='PLY_CAP'
 if result is None and termination!='DEADLINE':
  o=b.outcome(claim_draw=False)
  if o:result=o.result();termination=o.termination.name
 winner=None if result in (None,'1/2-1/2') else ('W' if result=='1-0' else 'B')
 hold=bool(winner is not None and any(e['side']!=winner for e in events))
 return {'scope':'EVAL_ONLY','source_gid':x['source_gid'],'seed':seed,'budget':budget,'stratum':x['stratum'],'original_result':x['original_result'],'mode':mode,'prefix':prefix,'moves':moves,'events':events,'claim':claim,'result':result,'termination':termination,'nodes':actual,'posthoc_hold':hold,'candidate_rows':sum(a['sel'] for a in moves)}
def run():
 started=time.monotonic();deadline=started+250;manifest=json.loads((here/'claim-pilot-manifest.json').read_text())
 assert len(manifest['seeds'])==28
 with (here/'claim-pilot-games.jsonl').open('x') as out,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as e:
  e.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
  for i,x in enumerate(manifest['seeds']):
   for mode in (('NO_CLAIM','RATIONAL') if i%2==0 else ('RATIONAL','NO_CLAIM')):
    if time.monotonic()>deadline:print('DEADLINE',i,flush=True);return
    g=play(e,x,mode,deadline);out.write(json.dumps(g,separators=(',',':'))+'\n');out.flush();os.fsync(out.fileno())
    if g['termination']=='DEADLINE':print('DEADLINE_PARTIAL',i,flush=True);return
   if i%4==3:print('PAIRS',i+1,flush=True)
 print('COMPLETE',56,'wall_s',time.monotonic()-started,sha(here/'claim-pilot-games.jsonl'),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['freeze','run']);a=p.parse_args()
 if a.mode=='freeze':freeze()
 else:run()
