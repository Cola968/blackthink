"""Research-only compatibility adapter. No active prepare/audit changes.

The production caller must retain its existing single producer lock. A frozen
index snapshot is opened only after every prior completed shard is accounted.
"""
from pathlib import Path
import contextlib,hashlib,json,sys
from lossless_index import *
def reference_paths(P):
 P=Path(P);B=P/'dot-hardware-bench'
 fixed=[P/'asp-kaggle-source/prior-opening-digests.txt',B/'teacher-fens.txt',P/'strict-node-check/fresh.fen',P/'node-contract/overrun-fixtures.fen',P/'see-perf/positions.fen',P/'nmp-interactions/fens.txt',P/'dot-40k-candidate-01/uniform40k-candidate.jsonl']
 require(all(f.is_file() for f in fixed),'required technical/prior reference missing')
 for rep in range(2):
  files=sorted((B/f'bench-selfplay-1-{rep}'/'games').glob('*.json'));require(bool(files),'bench reference missing');fixed.extend(files)
 return fixed
def build_protected_registry(P,out):
 """Make a *new* small registry; same conservative key universe as prepare-day-fast.
 Include ALL previous prior candidates, not only the 14,126 partial-filtered subset.
 Never call after accepted shards indexed; protected union must precede retained rows.
 """
 P=Path(P);out=Path(out);out.mkdir(parents=True,exist_ok=True);target=out/'protected-technical.jsonl';registry=out/'protected-registry.json'
 require(not target.exists() and not registry.exists(),'no overwrite')
 paths=reference_paths(P);hashes={str(f.relative_to(P)):sha(f) for f in paths}
 sys.path.insert(0,str(P/'asp-kaggle-source'));import chess,opening_keys as ok
 fixed=paths[:7];keys=[]
 for h in fixed[0].read_text().split():keybytes(h);keys.append(h)
 for p in fixed[1:6]:
  for l in p.read_text().splitlines():
   if l.strip():
    try:keys.append(ok.digest(chess.Board(l)))
    except ValueError:pass # same behavior as existing prepare; provenance still pinned
 for p in paths[7:]:
  for v in load(p)['samples']:keys.append(ok.digest(chess.Board(v['fen'])))
 with target.open('x') as f:
  for k in keys:f.write(json.dumps({'network_symmetry_sha256':k},sort_keys=True)+'\n')
 prior=fixed[6];count=sum(1 for _ in prior.open('rb'))
 r={'research_only':True,'train_authorization':False,'original_reference_sha256':hashes,'sources':[
 {'name':'protected-technical','path':target.name,'base':'registry','meta':{'source_sha256':sha(target),'row_count':len(keys),'reference_sha256':{k:v for k,v in hashes.items() if k!=str(prior.relative_to(P))}}},
 {'name':'protected-prior-candidates','path':str(prior.relative_to(P)),'base':'project','meta':{'source_sha256':hashes[str(prior.relative_to(P))],'row_count':count}}]}
 atomic_json(registry,r);return registry

def registry_sources(P,registry):
 P=Path(P);registry=Path(registry);r=load(registry);require(r['research_only'] and not r['train_authorization'],'protected registry scope')
 paths=reference_paths(P);actual={str(f.relative_to(P)):sha(f) for f in paths};require(actual==r['original_reference_sha256'],'protected source inventory/hash drift')
 out=[]
 for x in r['sources']:
  root=registry.parent if x['base']=='registry' else P;p=(root/x['path']).resolve();require(p.is_relative_to(root.resolve()) and sha(p)==x['meta']['source_sha256'],'compiled protected SHA')
  out.append((x['name'],Source(p,expected_sha=x['meta']['source_sha256'],expected_rows=x['meta']['row_count']),x['meta']))
 return out,actual

@contextlib.contextmanager
def prepare_view(db_path,P,base,current_shard,registry,historical_root):
 """Read-only replacement for prepare's protected set and separate historical search."""
 sources,inputs=registry_sources(P,registry);expected=inventory(base,current_shard-1)
 inputs.update({f"{Path(base).name}/shard-{m['shard']:04d}/retained-candidate.jsonl":m['source_sha256'] for _,m in expected})
 with Index(db_path,write=False) as ix:
  ix.verify_inventory(expected,[(n,m) for n,_,m in sources])
  hist=Historical64.pinned(historical_root)
  try:yield ix,hist,inputs
  finally:hist.close()

def build_index(db_path,P,base,through,registry,historical_root):
 """Resume idempotently; if interrupted, prior complete transactions survive.
 This may be expensive for a 100M corpus; not run by prototype."""
 sources,_=registry_sources(P,registry);expected=inventory(base,through)
 with Index(db_path) as idx:
  for n,s,m in sources:idx.add(n,s,m,kind='protected')
  hist=Historical64.pinned(historical_root)
  try:
   for s,m in expected:idx.add(f"shard-{m['shard']:04d}",s,m,historical=hist)
  finally:hist.close()
  idx.verify_inventory(expected,[(n,m) for n,_,m in sources]);return idx.audit_snapshot()

def append_after_final_audit(db_path,P,base,shard,registry,historical_root):
 """Only after finished marker + matching independent FINAL-AUDIT and REPORT.
 Caller holds existing single writer lock; failed add rolls back and blocks next prepare."""
 sources,_=registry_sources(P,registry);expected=inventory(base,shard);s,m=expected[-1]
 with Index(db_path) as idx:
  extras=[(n,v) for n,_,v in sources];idx.verify_inventory(expected[:-1],extras)
  hist=Historical64.pinned(historical_root)
  try:r=idx.add(f"shard-{m['shard']:04d}",s,m,historical=hist)
  finally:hist.close()
  idx.verify_inventory(expected,extras);return r
