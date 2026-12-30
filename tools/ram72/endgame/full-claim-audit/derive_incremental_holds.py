"""Generate immutable per-wave hold-ID sidecars from completed gate-bound audit receipts.
Does not read/change BTD payload or rewrite outcomes. No training clearance.
"""
import json,pathlib,os,hashlib
out=pathlib.Path(__file__).resolve().parent/'receipts'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
n=games=records=0
for p in sorted(out.glob('wave-*-incremental-binding.json')):
 b=json.loads(p.read_text());name=b['scope'];assert b['status']=='GATE_BOUND_COMPLETED_SCOPE' and b['gate_sha']=='ab68f734dacd2377cf7a92784fa4896a76a2c2dcc1dd46041da623d3177485ef'
 rp=out/(name+'-receipt.json');cp=out/(name+'-claims.jsonl');assert sha(rp)==b['audit_receipt_sha'] and sha(cp)==b['claims_sha']
 rows=[]
 for line in cp.open():
  x=json.loads(line)
  if x['first_loser'] is None:continue
  assert x['actual_result'] in ('1-0','0-1') and x['admitted']==x['first_loser_admitted_before']+x['first_loser_admitted_at_or_after']
  rows.append({'scope':name,'gid':x['gid'],'budget':x['budget'],'actual_result':x['actual_result'],'admitted':x['admitted'],'admitted_before_claim':x['first_loser_admitted_before'],'admitted_at_or_after_claim':x['first_loser_admitted_at_or_after'],'first_eventual_loser_claim':x['first_loser']})
 assert len(rows)==len({x['gid'] for x in rows})==b['eventual_loser_claim_games']
 assert sum(x['admitted_before_claim'] for x in rows)==b['admitted_before_claim'] and sum(x['admitted_at_or_after_claim'] for x in rows)==b['admitted_at_or_after_claim']
 hp=out/(name+'-hold-gameids.jsonl');content=''.join(json.dumps(x,separators=(',',':'),sort_keys=True)+'\n' for x in sorted(rows,key=lambda x:x['gid']))
 if hp.exists():assert hp.read_text()==content
 else:
  tmp=hp.with_suffix('.tmp');tmp.write_text(content);os.replace(tmp,hp)
 receipt={'status':'WHOLE_GAME_HOLD_ONLY','scope':name,'binding_sha':sha(p),'audit_receipt_sha':sha(rp),'claims_sha':sha(cp),'hold_gameids_sha':sha(hp),'hold_games':len(rows),'hold_rows':sum(x['admitted'] for x in rows),'policy':'Conservative exclusion from derived candidates; original natural outcomes unchanged. No training clearance.'}
 q=out/(name+'-hold-receipt.json')
 if q.exists():assert json.loads(q.read_text())==receipt
 else:
  tmp=q.with_suffix('.tmp');tmp.write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');os.replace(tmp,q)
 n+=1;games+=len(rows);records+=receipt['hold_rows']
 print(name,receipt['hold_games'],receipt['hold_rows'],receipt['hold_gameids_sha'])
print('COMPLETE_BOUND_SIDECARS',n,games,records)
