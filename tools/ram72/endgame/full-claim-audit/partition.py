"""Disjoint immutable inventory partition wrapper; no shared aggregate mutation."""
import argparse,time,json
from audit_full import frozen,here,checked,one_scope
p=argparse.ArgumentParser();p.add_argument('--lo',required=True,type=int);p.add_argument('--hi',required=True,type=int);p.add_argument('--seconds',type=int,default=240);a=p.parse_args()
assert 0<=a.lo<a.hi<=49 and 0<a.seconds<=270
m=json.loads((here/'full-manifest.json').read_text());assert m==json.loads(json.dumps(frozen()));deadline=time.monotonic()+a.seconds
for s in m['sources'][a.lo:a.hi]:
 if checked(s):continue
 if time.monotonic()>=deadline:break
 try:r=one_scope(s,deadline)
 except TimeoutError:print('TIMEOUT_SCOPE_NO_RECEIPT',s['scope'],flush=True);break
 print('VERIFIED',r['scope'],r['games'],r['admitted_records'],r['claim_games'],flush=True)
done=[checked(s) for s in m['sources'][a.lo:a.hi]]
print(json.dumps({'slice':[a.lo,a.hi],'complete_scopes':sum(x is not None for x in done),'games':sum(x['games'] for x in done if x),'admitted':sum(x['admitted_records'] for x in done if x)},indent=2),flush=True)
