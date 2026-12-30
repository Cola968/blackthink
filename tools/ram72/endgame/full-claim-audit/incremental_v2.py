"""Post-original OP3700 gate-bound sidecar auditor, no ongoing producer mutation.
Supersedes incremental.py, which was prepared before the new gate digest was known.
The original pinned audit_full.py and 49-scope receipts remain unchanged.
"""
import argparse,time,json,os
import audit_full as audit
from audit_full import runs,out,checked,one_scope,sha,here
GATE='ab68f734dacd2377cf7a92784fa4896a76a2c2dcc1dd46041da623d3177485ef'
gatepath=runs.parent/'quarantine-gate-op3700.json'
assert sha(gatepath)==GATE
g=json.loads(gatepath.read_text());assert g['quarantine_only'] is True and g['own_only'] is True and g['p0_pass'] is False
audit.gate=GATE
p=argparse.ArgumentParser();p.add_argument('--seconds',type=int,default=240);p.add_argument('--first',type=int,default=152);p.add_argument('--last',type=int,default=9999);a=p.parse_args()
assert 0<a.seconds<=270 and a.first>=152 and a.last>=a.first
deadline=time.monotonic()+a.seconds;sources=[]
for w in sorted(runs.glob('wave-*'),key=lambda p:int(p.name.split('-')[-1])):
 i=int(w.name.split('-')[-1]);v=w/'verified';q=v/'verified.json'
 if not a.first<=i<=a.last or not q.exists():continue
 rec=json.loads(q.read_text())
 if rec['status']!='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY':continue
 # Fail closed on any later gate change or mixed scope.
 for worker in rec['workers']:
  rp=w/worker['path']/'receipt.json';assert sha(rp)==worker['receipt_sha256']
  rr=json.loads(rp.read_text());assert rr['gate_sha256']==GATE,(w.name,'unexpected gate',rr['gate_sha256'])
 s={'scope':w.name,'verified_path':str(v.relative_to(runs)),'worker_root':str(w.relative_to(runs)),'verified_sha':sha(q),'terminal_games':sum(x['terminal_games'] for x in rec['workers']),'admitted_records':sum(x['rows'] for x in rec['files'].values())};sources.append(s)
def bind(s,r):
 p=out/(s['scope']+'-incremental-binding.json')
 z={'status':'GATE_BOUND_COMPLETED_SCOPE','scope':s['scope'],'gate_sha':GATE,'wrapper_sha':sha(__file__),'pinned_auditor_sha':sha(here/'audit_full.py'),'claim_core_sha':sha(here/'claim_core.py'),'verified_sha':s['verified_sha'],'audit_receipt_sha':sha(out/(s['scope']+'-receipt.json')),'claims_sha':r['claims_sha'],'gameids_sha':r['actual_game_ids_sha'],'eventual_loser_claim_games':sum(v.get('first_loser_decisive_games',0) for v in r['by_budget'].values()),'admitted_before_claim':sum(v.get('first_loser_admitted_before',0) for v in r['by_budget'].values()),'admitted_at_or_after_claim':sum(v.get('first_loser_admitted_at_or_after',0) for v in r['by_budget'].values())}
 if p.exists():assert json.loads(p.read_text())==z
 else:
  t=p.with_suffix('.tmp');t.write_text(json.dumps(z,indent=2,sort_keys=True)+'\n');os.replace(t,p)
 return z
for s in sources:
 x=checked(s)
 if x:
  bind(s,x);continue
 if time.monotonic()>=deadline:break
 try:r=one_scope(s,deadline)
 except TimeoutError:print('TIMEOUT_SCOPE_NO_RECEIPT',s['scope'],flush=True);break
 z=bind(s,r)
 print('VERIFIED',r['scope'],r['games'],r['admitted_records'],r['claim_games'],'hold_gids',z['eventual_loser_claim_games'],'hold_rows',z['admitted_before_claim']+z['admitted_at_or_after_claim'],flush=True)
done=[checked(s) for s in sources];bindings=[bind(s,x) for s,x in zip(sources,done) if x]
print(json.dumps({'scope':'POST_ORIGINAL_SIDEcars_ONLY','observed_complete_sources':len(sources),'audited_scopes':[x['scope'] for x in done if x],'games':sum(x['games'] for x in done if x),'admitted':sum(x['admitted_records'] for x in done if x),'hold_gids':sum(x['eventual_loser_claim_games'] for x in bindings),'hold_rows':sum(x['admitted_before_claim']+x['admitted_at_or_after_claim'] for x in bindings),'binding_sha':{x['scope']:sha(out/(x['scope']+'-incremental-binding.json')) for x in bindings}},indent=2),flush=True)
