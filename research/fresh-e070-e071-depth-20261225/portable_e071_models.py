"""Lossless portable exact E071 research BNNs from original Gen13, no raw data."""
from pathlib import Path
import numpy as np,json,hashlib,gzip,argparse
P=Path(__file__).resolve().parent
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
ORIGINAL='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
def xor(a,b):
 assert len(a)==len(b);return np.bitwise_xor(np.frombuffer(a,'u1'),np.frombuffer(b,'u1')).tobytes()
def create(base):
 assert sha(base)==ORIGINAL;r=json.load((P/'RESULT.json').open());out=P/'PORTABLE-DELTAS';out.mkdir(exist_ok=True);recipes=[]
 for x in r['results']:
  target=P/'RESEARCH-ONLY-E071-runs'/x['bnn'];assert sha(target)==x['bnn_sha256'];z=gzip.compress(xor(base.read_bytes(),target.read_bytes()),compresslevel=9,mtime=0);name=f'seed{x["seed"]}-arm{x["arm"]}.xor.gz';f=out/name;f.write_bytes(z)
  recipes.append(dict(seed=x['seed'],arm=x['arm'],bnn_sha256=sha(target),delta=name,delta_sha256=sha(f),delta_bytes=len(z)))
 (out/'MANIFEST.json').write_text(json.dumps(dict(scope='Research only portable E071 exact from original Gen13 BNN',original_sha256=ORIGINAL,recipes=recipes),indent=2)+'\n');print(recipes)
 restore(base,out,P/'PORTABLE-RESTORE-VERIFIED')
def restore(base,dest,out):
 assert sha(base)==ORIGINAL;r=json.load((dest/'MANIFEST.json').open());assert r['original_sha256']==ORIGINAL;out.mkdir(exist_ok=True)
 for x in r['recipes']:
  f=dest/x['delta'];assert sha(f)==x['delta_sha256'];raw=xor(base.read_bytes(),gzip.decompress(f.read_bytes()));assert hashlib.sha256(raw).hexdigest()==x['bnn_sha256'];(out/f'RESEARCH-ONLY-E071-seed{x["seed"]}-arm{x["arm"]}.bnn').write_bytes(raw)
 print('exact portable restored',len(r['recipes']))
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--original',type=Path,required=True);a.add_argument('--create',action='store_true');a.add_argument('--deltas',type=Path,default=P/'PORTABLE-DELTAS');a.add_argument('--out',type=Path,default=P/'restored');q=a.parse_args();create(q.original)if q.create else restore(q.original,q.deltas,q.out)
