from pathlib import Path
import tempfile,hashlib,json,sys,struct,subprocess
from lossless_index import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'asp-kaggle-source'))
import chess
from opening_keys import digest

def row(fen,g,split='train'):
 return dict(fen=fen,network_symmetry_sha256=digest(chess.Board(fen)),game_id=g,game_index=g%100000,split=split)
def rawfixture(base,name,rows):
 p=base/name;p.write_bytes(b''.join(json.dumps(r,sort_keys=True).encode()+b'\n' for r in rows));m={'source_sha256':sha(p),'row_count':len(rows)}
 return Source(p,expected_sha=m['source_sha256'],expected_rows=m['row_count']),m
def raises(fn,contains):
 try:fn()
 except ValueError as e:assert contains in str(e),e
 else:raise AssertionError('expected rejection: '+contains)
def mkshard(base,n,rows):
 d=base/f'shard-{n:04d}';d.mkdir();s,m=rawfixture(d,'retained-candidate.jsonl',rows);(d/'finished-utc.txt').write_text('fixture\n')
 atomic_json(d/'selection.json',dict(game_seed=244100000+n,shard_id=n,game_id_offset=n*100000,game_count=5000,train_authorization=False))
 atomic_json(d/'REPORT.json',{'accepted_quarantined':len(rows),'candidate_sha256':m['source_sha256'],'train_authorization':False})
 atomic_json(d/'FINAL-AUDIT.json',dict(all_rows_provenance_match=len(rows),all_rows_canonical_unique=len(rows),both_packs_exact_repack_match=len(rows),train_authorization=False));return d
def game(seq):
 b=chess.Board()
 for x in seq.split():b.push_uci(x)
 return b
with tempfile.TemporaryDirectory() as td:
 d=Path(td);a=game('e2e4 c7c5 g1f3');b=game('d2d4 d7d5 c1f4');c=game('e2e4 e7e5 f1c4');e=game('d2d4 g8f6 c2c4')
 # Mirror and original must have exact same full SHA. Another non-symmetric board must not.
 r1=row(a.fen(),100000);r2=row(b.fen(),100001);r3=row(c.fen(),200000,'validation');r4=row(e.fen(),200001)
 mirror=row(a.mirror().fen(),200004)
 assert r1['network_symmetry_sha256']==mirror['network_symmetry_sha256']!=r3['network_symmetry_sha256']
 f1=mkshard(d,1,[r1,r2]);f2=mkshard(d,2,[r3,r4]);expected=inventory(d,2)
 s,m=expected[0];gz=f1/'retained-candidate.jsonl.gz'
 rec=compress(s.path,gz,m['audit_sha256'],m['report_sha256'],m['source_sha256'],m['row_count'])
 assert s.path.is_file() and gzip.decompress(gz.read_bytes())==s.path.read_bytes() and list(Source(gz,Path(str(gz)+'.json'),m['source_sha256'],2).iterrows())==[r1,r2]
 with Index(d/'idx.sqlite') as idx:
  for s,m in inventory(d,2):idx.add(f"shard-{m['shard']:04d}",s,m,canonical=lambda r:digest(chess.Board(r['fen'])))
  assert idx.count()==4 and r1['network_symmetry_sha256'] in idx and mirror['network_symmetry_sha256'] in idx and idx.game_split('provider=dot|seed=244100002|shard=2',0)=='validation'
  assert bytes(32) not in idx
  assert idx.verify_inventory(inventory(d,2))==4
  s,m=inventory(d,2)[0];assert idx.add('shard-0001',s,m)['already_indexed']
  # Duplicate canonical mirrored row aborts entire source including preceding inserted candidate.
  fresh=row(game('c2c4 e7e5 b1c3').fen(),300001)
  s,m=rawfixture(d,'dup.jsonl',[fresh,mirror]);raises(lambda:idx.add('dup',s,m,namespace='provider=fixture|seed=1|shard=dup'),'duplicate canonical')
  assert idx.count()==4 and fresh['network_symmetry_sha256'] not in idx and idx.game_split('provider=fixture|seed=1|shard=dup',1) is None
  # Different position in the SAME game but opposite split must reject even if digest unique.
  cross=row(game('c2c4 c7c5 g2g3').fen(),200000,'train');s,m=rawfixture(d,'cross.jsonl',[cross]);raises(lambda:idx.add('cross',s,m,namespace='provider=dot|seed=244100002|shard=2'),'game crosses')
  assert idx.count()==4 and cross['network_symmetry_sha256'] not in idx
  # Wrong claimed canonical key cannot be accepted by independent verifier.
  bad=dict(fresh,network_symmetry_sha256='1'*64);s,m=rawfixture(d,'bad.jsonl',[bad]);raises(lambda:idx.add('bad',s,m,namespace='provider=fixture|seed=1|shard=bad',canonical=lambda r:digest(chess.Board(r['fen']))),'canonical/mirror')
  assert idx.count()==4
  r=idx.audit_snapshot();assert r['positions']==4
 with Index(d/'idx.sqlite',write=False) as ix:assert ix.verify_inventory(inventory(d,2))==4
 # Missing expected shard; completed later shard cannot be silently ignored.
 raises(lambda:inventory(d,3),'missing prior shard')
 raises(lambda:inventory(d,1),'unindexed later shard')
 # Corrupt compressed representation must fail closed even while raw still exists.
 with gz.open('ab') as f:f.write(b'bad')
 raises(lambda:shard_source(f1),'gzip bytes mismatch')
 # Same bare index, different providers/seeds/shards may belong to opposite splits.
 with Index(d/'namespaces.sqlite') as ix:
  s,m=rawfixture(d,'ns1.jsonl',[r1]);ix.add('ns1',s,m,namespace='provider=dot|seed=1|shard=1')
  s,m=rawfixture(d,'ns2.jsonl',[r3]);ix.add('ns2',s,m,namespace='provider=kaggle|seed=1|shard=1')
  assert ix.game_split('provider=dot|seed=1|shard=1',0)=='train' and ix.game_split('provider=kaggle|seed=1|shard=1',0)=='validation'
 # Abrupt process termination *during* Index.add transaction, no exception cleanup.
 db=d/'crash.sqlite';s,m=rawfixture(d,'crash.jsonl',[r1,r2])
 with Index(db):pass
 child='''import os,sys,json
sys.path.insert(0,sys.argv[1])
from lossless_index import *
class Crash(Source):
 def iterrows(self):
  q=super().iterrows();yield next(q);os._exit(17)
m=json.loads(sys.argv[4]);src=Crash(sys.argv[3],expected_sha=m['source_sha256'],expected_rows=m['row_count'])
with Index(sys.argv[2]) as d:d.add('crash',src,m,namespace='provider=fixture|seed=88|shard=1')
'''
 proc=subprocess.run([sys.executable,'-c',child,str(Path(__file__).parent.resolve()),str(db),str(s.path),json.dumps(m)]);assert proc.returncode==17
 with Index(db) as ix:
  assert ix.count()==0 and r1['network_symmetry_sha256'] not in ix and ix.game_split('provider=fixture|seed=88|shard=1',0) is None
  assert ix.add('crash',s,m,namespace='provider=fixture|seed=88|shard=1')['inserted']==2
  assert ix.audit_snapshot()['positions']==2
 # A finished directory with its retained source missing is a hard failure.
 miss=d/'shard-0003';miss.mkdir()
 for fn in ('finished-utc.txt','REPORT.json','FINAL-AUDIT.json','selection.json'):
  (miss/fn).write_bytes((f2/fn).read_bytes())
 vv=load(miss/'selection.json');vv.update(shard_id=3,game_id_offset=300000,game_seed=244100003);atomic_json(miss/'selection.json',vv)
 raises(lambda:shard_source(miss),'missing retained data')
 # Historical prefix collision intentionally conservatively blocks both full keys.
 p=d/'hist.u64';p.write_bytes(struct.pack('<QQ',2,100));h=Historical64([(p,sha(p),2)])
 assert (struct.pack('<Q',2)+b'a'*24) in h and (struct.pack('<Q',2)+b'b'*24) in h and struct.pack('<Q',7)+b'a'*24 not in h;h.close()
 # Exact full-SHA lookup does not conflate distinct 64-bit prefixes (historical policy above is separate).
 s,m=rawfixture(d,'prefix.jsonl',[dict(r1,network_symmetry_sha256=(struct.pack('<Q',8)+b'a'*24).hex()),dict(r2,network_symmetry_sha256=(struct.pack('<Q',8)+b'b'*24).hex())])
 with Index(d/'prefix.sqlite') as ix:assert ix.add('prefix',s,m,namespace='provider=fixture|seed=1|shard=prefix')['inserted']==2
print('PASS: lossless compressed raw parity, full SHA mirror duplicate, atomic rollback, cross split, canonical proof, inventory gap/later shard, gzip corruption, historical64 distinction, independent snapshot, provider+seed+shard namespaces, abrupt process crash rollback, missing retained source')
