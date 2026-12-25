"""Read-only exact key parsing performance benchmark on frozen fully audited source shard manifest."""
import hashlib,pathlib,json,re,time
P=pathlib.Path(__file__).parent.resolve()
h=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
M=P/'GEN17-NIGHT-CUMULATIVE-V37.json';A=P/'REALIZED-V4-INDEPENDENT-AUDIT-V25-20261225.json'
assert h(M)=='74608839241f74747e808bb46165adecd65223c85cee7dd7bbb76815c7234a11'
assert h(A)=='fac77777694a28e65383233dbfe0090681d6c568a89ef9bf5832c835690e954f'
m=json.loads(M.read_text());a=json.loads(A.read_text());shards=m['shards'];paths=[(P/s['name']/'retained.jsonl',s) for s in shards]
rx=re.compile(rb'"network_symmetry_sha256"\s*:\s*"([0-9a-f]{64})"')
def parse_old():
 seen=set();counts=[];start=time.monotonic();bytes_read=0
 for p,s in paths:
  assert h(p)==s['retained_sha256'];n=0
  with p.open() as f:
   for l in f:seen.add(json.loads(l)['network_symmetry_sha256']);n+=1
  counts.append(n);bytes_read+=p.stat().st_size
 return seen,counts,time.monotonic()-start,bytes_read
def parse_regex():
 seen=set();counts=[];start=time.monotonic();bytes_read=0
 for p,s in paths:
  b=p.read_bytes();assert hashlib.sha256(b).hexdigest()==s['retained_sha256'];keys=rx.findall(b);n=len(keys)
  assert n==b.count(b'\n') and n>0
  seen.update(k.decode('ascii') for k in keys);counts.append(n);bytes_read+=len(b)
 return seen,counts,time.monotonic()-start,bytes_read
old,c,t0,b0=parse_old();new,d,t1,b1=parse_regex()
assert old==new and c==d and sum(c)==len(old)==len(new) and b0==b1
# Exact lexical equivalence per source shard, including count, from both independently parsed records.
# Set equality suffices for dedup membership; order is intentionally not exposed.
results={'status':'TECHNICAL_READ_ONLY_EXACT_PARSE_BENCHMARK_NO_PRODUCTION_CHANGE','training_authorized':False,'manifest_sha256':h(M),'audit_sha256':h(A),'shards':len(paths),'canonical_rows':len(old),'bytes_read_each_logical_pass':b0,'old_json_hash_wall_seconds':t0,'new_regex_hash_wall_seconds':t1,'speed_ratio':t0/t1,'exact_membership_sha256':hashlib.sha256(''.join(sorted(old)).encode()).hexdigest(),'notes':'Every input file content hash checked against frozen manifest, per-shard row counts equal, exact global full-256-bit key membership equality. Timings sequential with possible OS cache/order/concurrent task effects. No producer change or future proof change.'}
f=P/'GEN17-KEY-SCAN-BENCHMARK-V37-20261225.json';f.write_text(json.dumps(results,indent=2));print(h(f),json.dumps(results))
