"""Public pinned UHO EPD endpoint audit for exclusion only; no training labels or PGN reconstruction."""
import pathlib,zipfile,hashlib,base64,collections,struct,sqlite3,json,os,sys,numpy as np,chess
from verify_night_selfplay import orbit,sha
p=pathlib.Path(__file__).parent
z=p/'UHO_Lichess_4852_v1.epd.zip'
assert sha(z)=='4e298f11e8acfa106babe02968f2e61582145e7874c59284690b20b9650e0e07'
snapshot=p/'original-night-snapshot.sqlite'
assert sha(snapshot)=='902c1c5aeb9718e72ba13350de3092b09b91bcf7de7cddc74279c42327c70ed1'
with sqlite3.connect(f'file:{snapshot}?mode=ro',uri=True) as db:
 assert db.execute('select count(*) from games').fetchone()[0]==67340
 known={x[0] for x in db.execute('select k from seen')}
assert len(known)==2744065
def canonical(fen,side):
 board=[]
 ranks=fen.split('/')
 assert len(ranks)==8 and side in ('w','b')
 for ri,rank in enumerate(ranks):
  file=0
  for x in rank:
   if x in '12345678': file+=int(x)
   else:
    assert x in 'PNBRQKpnbrqk' and file<8
    board.append(((7-ri)*8+file,'PNBRQKpnbrqk'.index(x)));file+=1
  assert file==8
 assert len(board)<=32 and sum(v==5 for _,v in board)==1 and sum(v==11 for _,v in board)==1
 ks=[]
 for flip,swap in [(0,False),(7,False),(56,True),(63,True)]:
  occ=0;n=bytearray(16)
  for i,(sq,v) in enumerate(sorted((s^flip,(x+6)%12 if swap else x) for s,x in board)):
   occ|=1<<sq;n[i//2]|=v<<(4*(i%2))
  ks.append(struct.pack('<Q16sB',occ,n,(side=='b')^swap))
 return min(ks)
allkeys=set();hits=set();counts=collections.Counter();h=hashlib.sha256();h384=hashlib.sha384();seen=0;parity=0
with zipfile.ZipFile(z) as f:
 assert f.namelist()==['UHO_Lichess_4852_v1.epd'] and f.getinfo(f.namelist()[0]).file_size==174889110
 with f.open(f.namelist()[0]) as src:
  for line in src:
   h.update(line);h384.update(line);seen+=1
   epd=line.decode('ascii').strip();fields=epd.split();k=canonical(fields[0],fields[1]);counts[fields[1]]+=1
   if seen<=4096 or seen%257==0:
    b=chess.Board(' '.join(fields[:6])) if len(fields)==6 and fields[4].isdigit() and fields[5].isdigit() else chess.Board.from_epd(epd)[0];assert b.is_valid() and k==orbit(b),(seen,epd)
    parity+=1
   allkeys.add(k)
   if k in known:hits.add(k)
   if seen%200000==0:print('checked',seen,'distinct',len(allkeys),'matches',len(hits),flush=True)
assert seen==2632036 and counts=={'w':1457270,'b':1174766}
assert h.hexdigest()=='7a7f6470615a69c6cf23d565417701d38732876f480af90d67b42abade35644a'
assert base64.b64encode(h384.digest()).decode()=='QHAU1P3LurcJr7UTRI7HZCVFsoYBWC3OTsBqZY/FfQA6VQo3MmECWtByB4gVACW5'
known_diag={bytes.fromhex(l.strip()) for l in (p.parent/'calibration/combined-known-diagnostic-calibration-overlap.hex').open()}
for name,keys in [('uho-exact-orbits.bin',allkeys),('uho-original-overlap.bin',hits),('uho-plus-diagnostic-original-overlap.bin',hits|known_diag)]:
 with (p/name).open('xb') as f:
  for k in sorted(keys):f.write(k)
dig=np.unique(np.fromiter((int.from_bytes(hashlib.sha256(k).digest()[:8],'little') for k in allkeys),dtype='<u8',count=len(allkeys)))
dig.tofile(p/'uho-digests.u64')
report={'status':'PARTIAL_UHO_CANDIDATE_ENDPOINT_SCOPE_ONLY','archive_sha256':sha(z),'official_decompressed_sha256':h.hexdigest(),'official_decompressed_sha384_b64':base64.b64encode(h384.digest()).decode(),'records':seen,'counts':counts,'parity_with_trusted_orbit':parity,'distinct_orbits':len(allkeys),'snapshot_rows':len(known),'snapshot_sha256':sha(snapshot),'overlap':len(hits),'overlap_already_diagnostic':len(hits&known_diag),'combined_original_overlap':len(hits|known_diag),'remaining_before_missing_holdouts':len(known)-len(hits|known_diag),'keys_sha256':sha(p/'uho-exact-orbits.bin'),'digest_sha256':sha(p/'uho-digests.u64'),'overlap_sha256':sha(p/'uho-original-overlap.bin'),'combined_sha256':sha(p/'uho-plus-diagnostic-original-overlap.bin'),'limitations':'Pinned official UHO candidate endpoint book matches historical count but actual test-book identity still unverified. EPD lacks full trajectories. Historical PGNs and Dec23 remain missing; new playon trajectories also needed. No training clearance. Fast exact encoder parity independently checked on prefix and distributed sample.'}
(p/'audit.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2),flush=True)
