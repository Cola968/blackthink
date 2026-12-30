"""Read-only, source-pinned independent N6 diagnostic FEN membership audit."""
import argparse,base64,collections,gzip,hashlib,json,sys,sqlite3
from pathlib import Path
import numpy as np
import chess
from verify_night_selfplay import orbit
ITEMS=json.loads("[{\"ref\":\"46451bbbc0beea144baac4f26750f65519c2568f\",\"path\":\"docs/V0.5/n6-diagnosis/positions.jsonl.gz\",\"git_sha\":\"c2ba9464f92b099d98fcc454f2b9e43e79fa06f6\",\"size\":40110},{\"ref\":\"74592dfaecb4110ca39b646e90dc2f90a3079eb3\",\"path\":\"docs/V0.5/artifacts/n6-budget-study/study512.jsonl\",\"git_sha\":\"1b7dd358a9f0fed7f384c75e228d6c9d61651c4f\",\"size\":345350}]")
def main():
 a=argparse.ArgumentParser();a.add_argument('source',type=Path);a.add_argument('--stdin-size',type=int);a.add_argument('--prior',type=Path,required=True);a.add_argument('--current',type=Path,required=True);a.add_argument('--db',type=Path);a.add_argument('--out',type=Path);a.add_argument('--new-out',type=Path);a=a.parse_args()
 payload=json.loads(sys.stdin.buffer.read(a.stdin_size)) if a.stdin_size else None
 if payload: assert len(payload)==len(ITEMS) and [{k:v for k,v in x.items() if k!='b64'} for x in payload]==ITEMS
 def member(ks,p):
  arr=np.memmap(p,mode='r',dtype='<u8');d=np.fromiter((int.from_bytes(hashlib.sha256(k).digest()[:8],'little') for k in ks),dtype='<u8')
  idx=np.searchsorted(arr,d);return (idx<len(arr))&(arr[np.minimum(idx,len(arr)-1)]==d)
 allkeys=set(); reports={}
 for s in ITEMS:
  b=base64.b64decode(next(x['b64'] for x in payload if x['path']==s['path']),validate=True) if payload else (a.source/s['path']).read_bytes()
  assert len(b)==s['size'] and hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==s['git_sha']
  d=gzip.decompress(b) if s['path'].endswith('.gz') else b
  rows=[json.loads(l) for l in d.splitlines()]
  ks=set()
  for row in rows:
   board=chess.Board(row['fen']);assert board.is_valid();ks.add(orbit(board))
  ks=sorted(ks);allkeys.update(ks)
  reports[s['path']]=dict(sha256=hashlib.sha256(b).hexdigest(),rows=len(rows),distinct=len(ks),prior_ABC_members=int(member(ks,a.prior).sum()),current_members=int(member(ks,a.current).sum()))
 ks=sorted(allkeys);prior=member(ks,a.prior);current=member(ks,a.current);assert not np.any(prior&~current);new=[k for k,e in zip(ks,current) if not e]
 hits=newhits=0
 if a.db:
  with sqlite3.connect(f'file:{a.db}?mode=ro',uri=True) as db:
   for k,e in zip(ks,current):
    if db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone():hits+=1;newhits+=int(not e)
 full=''.join(k.hex()+'\n' for k in ks).encode();fresh=''.join(k.hex()+'\n' for k in new).encode()
 for p,b in ((a.out,full),(a.new_out,fresh)):
  if p:
   with p.open('xb') as f:f.write(b)
 print(json.dumps(dict(status='EVAL_ONLY_PARTIAL_DIAGNOSTIC_SCOPE',reports=reports,distinct_orbits=len(ks),prior_ABC_members=int(prior.sum()),current_members=int(current.sum()),new_missing=len(new),db_matches=hits,db_new_matches=newhits,full_sha256=hashlib.sha256(full).hexdigest(),new_sha256=hashlib.sha256(fresh).hexdigest()),indent=2,sort_keys=True))
if __name__=='__main__':main()
