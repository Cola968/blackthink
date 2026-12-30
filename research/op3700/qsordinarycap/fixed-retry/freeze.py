import pathlib,json,hashlib,random,collections,struct,os,sys
import chess,chess.pgn,numpy as np
B=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72');D=pathlib.Path('/tmp/AG03-QSOC-FIXED-RETRY-20261230');sys.path.insert(0,str(B/'night'));from verify_night_selfplay import orbit
assert os.sched_getaffinity(0)=={4}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
opfile=B/'night/opus-tierDE-20261230/diagnosis-roots.u64';dg=B/'night/handover-g3/known-all-digests-claimsafe-v2-quiet-1401-20261230.u64'
assert sha(opfile)=='e6c5591664c25671a1433f4320698e716420e6b4761b3c4e0ef608aef06b7dab'and sha(dg)=='52de653cd76d122f1e8e96df74e31637bb06f0b2d7d1d0ab62f5b86427bc3dcd'
opus={x[0]for x in struct.iter_unpack('<Q',opfile.read_bytes())};assert len(opus)==4270
arr=np.memmap(dg,dtype='<u8',mode='r');assert len(arr)>0
old=set();pins=[];failed_path=B/'endgame/qsordinarycap-20261230/fixed-aborted/audit/eval-only-orbits.hex';assert sha(failed_path)=='b3d56ee11a0402864773beb715b4578b0fb9e78eb68c237e23e8c539af34fde7';failed=set(failed_path.read_text().splitlines());old.update(failed);pins.append([str(failed_path),sha(failed_path)])
for p in [B/'endgame/qsordinarycap-20261230/all-eval-only-orbits.hex',B/'endgame/qsevasionfloor-20261230/all-eval-only-orbits.hex',B/'endgame/see-independent-oracle-20261230/eval-only-orbits.hex',B/'root-runnerup-20261230/eval-only-orbits.hex']:
 pins.append([str(p),sha(p)]);old.update(p.read_text().splitlines())
assert pins[1][1]=='b3b7ebc7225eb5979fd6954e0c134a409f5b5e963caf22db61b6bd479fa7422c'
def digest(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],'little')
def known(k):
 if k.hex()in old:return True
 h=np.uint64(digest(k));i=int(np.searchsorted(arr,h));return i<len(arr)and arr[i]==h
prior_open=set();opening_pins=[]
p=B/'calibration/calibration-20261230.pgn';assert sha(p)=='87d967aae0c08464cd180b4923cf4e3c6335f53250fa94b5fd073b4b191e1441';opening_pins.append([str(p),sha(p)])
with p.open()as f:
 while True:
  g=chess.pgn.read_game(f)
  if g is None:break
  h=[m.uci()for m in g.mainline_moves()]
  if len(h)>=16:prior_open.add(tuple(h[:16]))
for p in [B/'endgame/qsordinarycap-20261230/generation/seeds-4.jsonl',B/'endgame/qsordinarycap-20261230/generation/seeds-5.jsonl']:
 opening_pins.append([str(p),sha(p)])
 for l in p.open():
  h=json.loads(l).get('history',[])
  if len(h)>=16:prior_open.add(tuple(h[:16]))
for p in [B/'root-runnerup-20261230/manifest.json',B/'endgame/corr-evidence-screen-20261230/frozen/manifest.json',B/'endgame/corr-evidence-20261230/frozen/manifest.json',B/'endgame/see-timed-frozen-20261230/manifest.json',B/'night/adaptive-eval-pilot-20261230/manifest.json',B/'night/direct-budget-eval-20261230/frozen/manifest.json',B/'endgame/deep-midgame5-20261230/frozen/manifest.json']:
 j=json.loads(p.read_text());opening_pins.append([str(p),sha(p)])
 for r in j.get('starts',j.get('rows',[])):
  h=r.get('history',[])
  if len(h)>=16:prior_open.add(tuple(h[:16]))
fp=B/'endgame/qsordinarycap-20261230/fixed-aborted/prefix-attempts.jsonl';opening_pins.append([str(fp),sha(fp)])
for l in fp.open():
 h=json.loads(l)['history']
 if len(h)==16:prior_open.add(tuple(h))
chosen=[];used=set();allkeys=set();counts=collections.Counter();V={1:100,2:310,3:330,4:500,5:950}
with(D/'prefix-attempts.jsonl').open('x')as f:
 for i in range(2048):
  seed=770037002026125000+i;rng=random.Random(seed);b=chess.Board();hist=[];keys={orbit(b)};hit=digest(orbit(b))in opus;failed_hit=False;reason=None
  for _ in range(16):
   if b.is_game_over(claim_draw=False):reason='terminal_prefix';break
   legal=sorted(b.legal_moves,key=lambda m:m.uci());quiet=[m for m in legal if not b.is_capture(m)and not b.gives_check(m)]
   z=rng.choice(quiet if quiet and rng.random()<.75 else legal);hist.append(z.uci());b.push(z);k=orbit(b);keys.add(k);hit|=digest(k)in opus;failed_hit|=len(hist)>=2 and k.hex()in failed
  allkeys.update(keys);k=orbit(b)
  if reason is None:
   material=[sum(len(b.pieces(t,col))*v for t,v in V.items())for col in(True,False)]
   npm=sum(len(b.pieces(t,col))*v for t,v in((2,3),(3,3),(4,5),(5,9))for col in(True,False))
   if hit:reason='opus_root_path_hit'
   elif failed_hit:reason='failed_prior_path_hit_from_ply2'
   elif b.is_game_over(claim_draw=False)or b.is_check()or len(list(b.legal_moves))<12:reason='terminal_check_or_legal'
   elif abs(material[0]-material[1])>200 or npm<24:reason='material'
   elif b.can_claim_draw():reason='claim'
   elif tuple(hist)in prior_open:reason='prior_opening'
   elif k in used or known(k):reason='known_or_duplicate_root'
   else:
    reason='selected';used.add(k);prior_open.add(tuple(hist));chosen.append(dict(id=f'QSOC-RETRY-{i:04d}',seed=seed,history=hist.copy(),fen=b.fen(),feature_orbit=k.hex()))
  counts[reason]+=1;f.write(json.dumps(dict(seed=seed,history=hist,reason=reason,root_orbit=k.hex()),separators=(',',':'))+'\n');f.flush()
  if len(chosen)==100:break
(D/'all-attempted-prefix-orbits.hex').write_text(''.join(k.hex()+'\n'for k in sorted(allkeys)))
res=dict(attempts=sum(counts.values()),selected=len(chosen),counts=dict(counts),prefix_keys=len(allkeys),keys_sha=sha(D/'all-attempted-prefix-orbits.hex'),gate=len(chosen)==100)
if len(chosen)==100:
 assert len({tuple(s['history'])for s in chosen})==100 and len({s['feature_orbit']for s in chosen})==100
 m=dict(schema='QSOC_FIXED_100_PAIRS_RETRY_V1',scope='EVAL_ONLY',seed_base=770037002026125000,seed_cap=2048,paired_bootstrap_seed=370020261243,pairs=100,nodes=10000,conditional_native_max=10001,failed_path_sha=sha(failed_path),failed_path_exclusion_from_ply=2,source_opus_sha=sha(opfile),known_digest_sha=sha(dg),known_key_pins=pins,opening_pins=opening_pins,starts=chosen)
 (D/'manifest.json').write_text(json.dumps(m,indent=2,sort_keys=True)+'\n');res['manifest_sha']=sha(D/'manifest.json')
(D/'freeze-result.json').write_text(json.dumps(res,indent=2)+'\n');print(res)

