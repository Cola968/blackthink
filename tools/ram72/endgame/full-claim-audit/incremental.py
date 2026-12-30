"""Audit only already complete post-original verified waves, no production mutation.
Writes exactly one immutable sidecar receipt + claim events + full GID inventory per wave."""
import argparse,time,json
from audit_full import runs,out,checked,one_scope,sha
p=argparse.ArgumentParser();p.add_argument('--seconds',type=int,default=240);p.add_argument('--first',type=int,default=152);p.add_argument('--last',type=int,default=9999);a=p.parse_args()
assert 0<a.seconds<=270 and a.first>=152 and a.last>=a.first
deadline=time.monotonic()+a.seconds;sources=[]
for w in sorted(runs.glob('wave-*'),key=lambda p:int(p.name.split('-')[-1])):
 i=int(w.name.split('-')[-1]);v=w/'verified';q=v/'verified.json'
 if not a.first<=i<=a.last or not q.exists():continue
 rec=json.loads(q.read_text())
 if rec['status']!='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY':continue
 s={'scope':w.name,'verified_path':str(v.relative_to(runs)),'worker_root':str(w.relative_to(runs)),'verified_sha':sha(q),'terminal_games':sum(x['terminal_games'] for x in rec['workers']),'admitted_records':sum(x['rows'] for x in rec['files'].values())};sources.append(s)
for s in sources:
 if checked(s):continue
 if time.monotonic()>=deadline:break
 try:r=one_scope(s,deadline)
 except TimeoutError:print('TIMEOUT_SCOPE_NO_RECEIPT',s['scope'],flush=True);break
 print('VERIFIED',r['scope'],r['games'],r['admitted_records'],r['claim_games'],flush=True)
done=[checked(s) for s in sources]
print(json.dumps({'scope':'POST_ORIGINAL_SIDEcars_ONLY','observed_complete_sources':len(sources),'audited_scopes':[x['scope'] for x in done if x],'games':sum(x['games'] for x in done if x),'admitted':sum(x['admitted_records'] for x in done if x),'receipt_sha':{x['scope']:sha(out/(x['scope']+'-receipt.json')) for x in done if x}},indent=2),flush=True)
