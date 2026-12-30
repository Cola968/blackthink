"""Immutable historical V1 cleanup against final known-scope V2 digest gate.
Only runs after the V1 deadline, or accepts an explicit immutable snapshot
of completed V1 receipts and associated sidecars. No training clearance.
"""
import argparse,collections,hashlib,json,pathlib,sqlite3
import chess,numpy as np
from verify_night_selfplay import REC,board_from_key,packed,orbit,sha
from gate_v2 import gate_load

def readj(p): return json.loads(p.read_text())
def main():
 p=argparse.ArgumentParser()
 p.add_argument('--root',required=True);p.add_argument('--gate',required=True);p.add_argument('--gate-sha256',required=True)
 p.add_argument('--terminal',required=True,help='Immutable copied V1 DEADLINE_COMPLETE status')
 p.add_argument('--terminal-sha256',required=True);p.add_argument('--out',required=True);p.add_argument('--preflight-snapshot',action='store_true')
 a=p.parse_args()
 root=pathlib.Path(a.root).resolve();base=root.parent;end=base.parent/'endgame';out=pathlib.Path(a.out).resolve()
 assert not out.exists()
 cfg,checked=gate_load(a.gate,a.gate_sha256,'QUARANTINE_ONLY')
 term=pathlib.Path(a.terminal);assert sha(term)==a.terminal_sha256
 state=readj(term);assert state['status']==('WAVE_COMPLETE' if a.preflight_snapshot else 'DEADLINE_COMPLETE') and 'controller' not in state
 last=state['next_wave']-1;target=sum(state['totals'].values());assert last>=152
 original=base/'quality-final-20261230.json';q=readj(original)
 assert q['total_rows']==2744065 and len(q['receipts'])==49
 audit=end/'drawclaim-audit/full-original';claim=audit/'derived-hold-gameids.jsonl'
 assert sha(claim)=='da79775780e812f798545b2770a626016825ff6ec7faf672880ac2e36a32f015'
 origclaims={int(x['gid']):int(x['admitted']) for x in map(json.loads,claim.read_text().splitlines())}
 assert len(origclaims)==982 and sum(origclaims.values())==88415
 claims=dict(origclaims);sources=dict(q['receipts']);inputs={'terminal':sha(term),'gate':a.gate_sha256,'original_quality':sha(original),'original_claims':sha(claim)}
 for w in range(152,last+1):
  rel=f'runs/wave-{w:03d}/verified/verified.json';rp=root/rel
  # Gaps from abandoned/recovered V1 scopes carry no verified publication.
  if not rp.exists(): continue
  rec=readj(rp);assert rec['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY' and rec.get('schema')!='RAM72_CLAIMSAFE_VERIFIED_V2'
  sid=f'wave-{w:03d}';d=audit/'receipts'
  bp=d/f'{sid}-incremental-binding.json';hp=d/f'{sid}-hold-receipt.json';gp=d/f'{sid}-hold-gameids.jsonl';ap=d/f'{sid}-receipt.json'
  b=readj(bp);h=readj(hp)
  assert b['verified_sha']==sha(rp) and b['status']=='GATE_BOUND_COMPLETED_SCOPE' and b['gate_sha']=='ab68f734dacd2377cf7a92784fa4896a76a2c2dcc1dd46041da623d3177485ef'
  assert b['audit_receipt_sha']==sha(ap)==h['audit_receipt_sha'] and h['binding_sha']==sha(bp) and h['hold_gameids_sha']==sha(gp)
  cl={int(x['gid']):int(x['admitted']) for x in map(json.loads,gp.read_text().splitlines())}
  assert not (cl.keys()&claims.keys()) and len(cl)==h['hold_games']==b['eventual_loser_claim_games'] and sum(cl.values())==h['hold_rows']
  claims.update(cl);sources[rel]=sha(rp);inputs[sid+'_holds']=sha(hp)
 efiles=[base/'adaptive-eval-pilot-20261230/eval-only-source-game-ids.txt',base/'direct-budget-eval-20261230/frozen/eval-only-source-game-ids.txt',end/'corr-evidence-20261230/frozen/eval-only-source-game-ids.txt',end/'corr-evidence-screen-20261230/frozen/eval-only-source-game-ids.txt',end/'deep-midgame5-20261230/frozen/eval-only-source-game-ids.txt']
 ev=set()
 for f,n in zip(efiles,(256,128,128,100,5)):
  g={int(x) for x in f.read_text().splitlines()};assert len(g)==n;ev.update(g);inputs[str(f.relative_to(base.parent))]=sha(f)
 cp=end/'drawclaim-audit/claim-pilot-manifest.json';z=readj(cp);assert len(z['seeds'])==28;ev.update(int(x['source_gid']) for x in z['seeds']);inputs['claim_pilot']=sha(cp);assert len(ev)==645
 # Scan read-only exact canonical keys against the sorted pinned digest list.
 # Includes any later V2 rows in the DB snapshot conservatively; only V1 receipt
 # files below determine retained/excluded counts. Hash collisions are held.
 digs=np.memmap(checked('known_all_digests'),dtype='<u8',mode='r');assert np.all(digs[1:]>digs[:-1])
 hits=set();count=0
 with sqlite3.connect(f'file:{root}/night-dedup.sqlite?mode=ro',uri=True,timeout=30) as db:
  db.execute('BEGIN')
  rows=db.execute('SELECT k FROM seen')
  while batch:=rows.fetchmany(100000):
   keys=[bytes(x[0]) for x in batch];assert all(len(k)==25 for k in keys)
   vals=np.fromiter((int.from_bytes(hashlib.sha256(k).digest()[:8],'little') for k in keys),dtype='<u8',count=len(keys))
   ix=np.searchsorted(digs,vals);valid=ix<len(digs);ix=np.minimum(ix,len(digs)-1);keep=valid&(digs[ix]==vals)
   hits.update(k for k,t in zip(keys,keep) if t);count+=len(keys)
 assert count>=target
 print('matched canonical protected keys', len(hits), 'snapshot rows',count,flush=True)
 rm={}
 for k in hits:
  b=board_from_key(k);assert orbit(b)==k;h=b.transform(chess.flip_horizontal)
  for b2 in (b,h,b.mirror(),h.mirror()):
   v=packed(b2);assert v not in rm or rm[v]==k;rm[v]=k
 out.mkdir(exist_ok=False)
 keyfile=out/'known-digest-snapshot-hit-orbits.bin';keyfile.write_bytes(b''.join(sorted(hits)))
 result=collections.Counter();observed_claim=collections.Counter();observed_hit=set();observed_eval=set();files=[]
 for rel,expected in sources.items():
  rp=root/rel;assert sha(rp)==expected; rec=readj(rp)
  assert rec['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY' and rec.get('schema')!='RAM72_CLAIMSAFE_VERIFIED_V2'
  for name,m in rec['files'].items():
   f=rp.parent/name;data=f.read_bytes();assert hashlib.sha256(data).hexdigest()==m['sha256'] and len(data)==REC.size*m['rows']
   kept=bytearray();counts=collections.Counter()
   for i in range(0,len(data),REC.size):
    row=data[i:i+REC.size];gid=int.from_bytes(row[28:32],'little');k=rm.get(row[:24]+row[27:28]);c=gid in claims;e=gid in ev
    if c:observed_claim[gid]+=1
    if e:observed_eval.add(gid)
    if k is not None:observed_hit.add(k)
    reason=(1 if c else 0)|(2 if e else 0)|(4 if k is not None else 0)
    counts[str(reason)]+=1
    if reason==0:kept.extend(row)
   dst=out/pathlib.Path(rel).parent/name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(kept)
   assert len(kept)//REC.size==counts['0'] and sum(counts.values())==m['rows']
   result.update(counts);files.append({'path':str(dst.relative_to(out)),'source_sha256':m['sha256'],'sha256':sha(dst),'input_rows':m['rows'],'retained':counts['0'],'exclusive_reason_mask_counts':dict(counts)})
 assert dict(observed_claim)=={k:n for k,n in claims.items() if n} and sum(result.values())==target
 for item in files:
  d=(out/item['path']).read_bytes();assert hashlib.sha256(d).hexdigest()==item['sha256']
  for i in range(0,len(d),REC.size):
   row=d[i:i+REC.size];g=int.from_bytes(row[28:32],'little');assert g not in claims and g not in ev and row[:24]+row[27:28] not in rm
 receipt={'status':'PARTIAL_KNOWN_SCOPE_V1_'+('PREFLIGHT' if a.preflight_snapshot else 'TERMINAL')+'_DERIVATIVE_QUARANTINE_ONLY_NO_TRAINING','source_rows':target,'kept':result['0'],'excluded':target-result['0'],'last_v1_wave':last,'mask_legend':{'1':'whole game potential eventual loser claim','2':'whole game evaluation source','4':'known protected symmetric digest hit (conservative)'},'exclusive_reason_mask_counts':dict(result),'claim_hold_gids':len(claims),'claim_rows':sum(claims.values()),'eval_source_gids':len(ev),'eval_source_gids_observed':len(observed_eval),'known_protected_keys_observed':len(observed_hit),'snapshot_database_rows':count,'snapshot_hits':len(hits),'snapshot_hit_keys_sha256':sha(keyfile),'inputs':inputs,'source_receipts':sources,'files':files,'limitations':'Strict historical holdout incomplete. Raw originals immutable; no label rewrites; no training or handoff as cleared data.'}
 (out/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
 print({k:v for k,v in receipt.items() if k not in ('files','inputs','source_receipts')},flush=True)
if __name__=='__main__':main()
