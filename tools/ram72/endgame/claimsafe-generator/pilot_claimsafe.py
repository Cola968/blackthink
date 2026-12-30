"""Small actual G3 integration pilot using prior claim-pilot seeds, not fresh training."""
import pathlib,json,time,collections
import chess.engine
from targeted import gate_read
from produce_claimsafe import generate
from verify_claimsafe import verify
from verify_night_selfplay import sha,orbit
import chess
here=pathlib.Path(__file__).parent.resolve();root=here.parent.parent/'night/handover-g3';prior=here.parent/'drawclaim-audit'
exe,net,dig=gate_read(root/'quarantine-gate.json');m=json.loads((prior/'claim-pilot-manifest.json').read_text())
rows=[]
for budget in (10000,20000):
 for label in ('LOSER_CLAIM_ALL','WINNER_CLAIM','AUTOMATIC_DRAW'):
  rows.append(next(x for x in m['seeds'] if x['budget']==budget and x['stratum']==label))
manifest={'scope':'EVAL_ONLY integration replay','seeds':rows,'engine_sha':sha(exe),'net_sha':sha(net),'source_sha':sha(here/'produce_claimsafe.py'),'verifier_sha':sha(here/'verify_claimsafe.py'),'source_claim_pilot_sha':sha(prior/'claim-pilot-manifest.json')}
(here/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n');print('FROZEN',len(rows),sha(here/'manifest.json'),flush=True)
keys=set();stats=collections.Counter();details=[];deadline=time.monotonic()+120
with chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as e,(here/'games.jsonl').open('x') as out:
 e.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
 for i,x in enumerate(rows):
  g=generate(e,x['seed'],4200000000+i,x['budget'],deadline,dig);assert g is not None
  v=verify(g);assert g['result']==x['original_result'],(x,g['result'])
  stats[v['status']]+=1;stats['raw_candidates']+=v['raw_candidates'];stats['admitted_candidates']+=v['admitted_candidates'];stats['claim_events']+=len(g['claims']);stats['native_nodes']+=g['native_nodes']
  b=chess.Board(g['initial_fen']);keys.add(orbit(b))
  events={a['ply']:a for a in g['claims']}
  for ply,u in enumerate(g['prefix']+[a['uci'] for a in g['search']]):
   if ply in events:
    for m in events[ply]['witnesses'].values():
     if m:b.push_uci(m);keys.add(orbit(b));b.pop()
   b.push_uci(u);keys.add(orbit(b))
  out.write(json.dumps(g,separators=(',',':'))+'\n');out.flush()
  details.append({'budget':g['budget'],'stratum':x['stratum'],'result':g['result'],'claims':len(g['claims']),**v})
 print('ACTUAL COMPLETE',len(details),flush=True)
(here/'eval-only-orbits.hex').write_text(''.join(k.hex()+'\n' for k in sorted(keys)))
report={'status':'COMPLETE','games':len(details),'stats':dict(stats),'details':details,'ledger_sha':sha(here/'games.jsonl'),'manifest_sha':sha(here/'manifest.json'),'eval_keys':len(keys),'eval_keys_sha':sha(here/'eval-only-orbits.hex'),'note':'Previously sampled seeds, selected candidate counts hypothetical, no BTD writes or training.'}
(here/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2))
