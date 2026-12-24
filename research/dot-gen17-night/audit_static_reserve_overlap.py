#!/usr/bin/env python3
"""Actual frozen fresh technical reserve cross-check; old immutable shards untouched."""
import collections,hashlib,json,pathlib,sys,numpy as np
P=pathlib.Path(__file__).resolve().parent;D=P/'static-tech-fresh-20261225'
sha=lambda p: hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
r=json.loads((D/'RESERVE.json').read_text());assert sha(D/'full-path-keys.txt')==r['full_path_keys_sha256']=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50' and sha(D/'fens.json')==r['selected_sha256']
keys=set((D/'full-path-keys.txt').read_text().splitlines());sel={x['key'] for x in json.load(open(D/'fens.json'))};assert len(keys)==6023 and len(sel)==128 and sel<=keys
hits=[];source=[];s=0;rows=0
for d in sorted(P.glob('shard-*')):
 if not (d/'REPORT.json').exists():continue
 rep=json.loads((d/'REPORT.json').read_text());f=d/'retained.jsonl';assert sha(f)==rep['files']['retained.jsonl'];n=0;h=0
 for line in f.open():
  x=json.loads(line);k=x['network_symmetry_sha256'];n+=1
  if k in keys:h+=1;hits.append({'shard':d.name,'game_id':x['game_id'],'ply':x['ply'],'key':k})
  s+=k in sel
 assert n==rep['eligible_local_candidates'];rows+=n
 if rep.get('static_technical_reserve_sha256'):assert rep['static_technical_reserve_sha256']==r['full_path_keys_sha256'] and h==0
 source.append({'shard':d.name,'report_sha256':sha(d/'REPORT.json'),'rows':n,'hits':h,'after_pin':bool(rep.get('static_technical_reserve_sha256'))})
assert s==0
output=pathlib.Path(sys.argv[1]);assert not output.exists()
np.array(sorted({int.from_bytes(bytes.fromhex(k)[:8],'little') for k in keys}),dtype='<u8').tofile(D/'full-path-digests.u64')
result={'status':'TECHNICAL_RESERVE_AUDIT_ONLY','training_authorized':False,'rows':rows,'selected_position_hits':s,'full_path_hits':hits,'reserve_keys_sha256':r['full_path_keys_sha256'],'digest_u64_sha256':sha(D/'full-path-digests.u64'),'source':source,'note':'Known prior full-path hits must be excluded in V7 strict gate; no immutable source changed. Selected diagnostic positions never intersect known candidate rows.'}
output.write_text(json.dumps(result,indent=2,sort_keys=True));print(sha(output),len(hits),rows,result['digest_u64_sha256'])
