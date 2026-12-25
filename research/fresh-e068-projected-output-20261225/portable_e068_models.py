"""Portable exact E068 BNNs from the matched E065 BNNs; no raw data or training."""
from pathlib import Path
import numpy as np,sys,json,hashlib,gzip,argparse
P=Path(__file__).resolve().parent
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
def xor(a,b):
 assert len(a)==len(b);return np.bitwise_xor(np.frombuffer(a,'u1'),np.frombuffer(b,'u1')).tobytes()
def create(base):
 r=json.load((P/'RESULT.json').open());prior=json.load((P.parent/'active-width/RESULT.json').open());old={(x['seed'],x['width']):x for x in prior['results']};out=P/'PORTABLE-DELTAS';out.mkdir(exist_ok=True);recipes=[]
 for x in r['results']:
  key=x['seed'],x['width'];f=base/f'RESEARCH-ONLY-E065-seed{key[0]}-H{key[1]}.bnn';assert sha(f)==old[key]['bnn_sha256'];target=P/'RESEARCH-ONLY-E068-runs'/x['bnn'];assert sha(target)==x['bnn_sha256']
  z=gzip.compress(xor(f.read_bytes(),target.read_bytes()),compresslevel=9,mtime=0);name=f'seed{key[0]}-H{key[1]}.xor.gz';pieces=[]
  for i in range(0,len(z),48000):
   n=name+f'.part{i//48000:02d}';d=out/n;d.write_bytes(z[i:i+48000]);pieces.append(dict(name=n,sha256=sha(d),bytes=d.stat().st_size))
  recipes.append(dict(seed=key[0],width=key[1],base_sha256=sha(f),bnn_sha256=sha(target),delta_sha256=hashlib.sha256(z).hexdigest(),delta_bytes=len(z),pieces=pieces))
 (out/'MANIFEST.json').write_text(json.dumps(dict(scope='Research only portable E068 exact from matched E065 BNN',recipes=recipes),indent=2)+'\n');print(recipes)
 restore(base,out,P/'PORTABLE-RESTORE-VERIFIED')
def restore(base,dest,out):
 r=json.load((dest/'MANIFEST.json').open());out.mkdir(exist_ok=True)
 for x in r['recipes']:
  key=x['seed'],x['width'];f=base/f'RESEARCH-ONLY-E065-seed{key[0]}-H{key[1]}.bnn';assert sha(f)==x['base_sha256'];parts=[]
  for p in x['pieces']:
   d=dest/p['name'];assert sha(d)==p['sha256'] and d.stat().st_size==p['bytes'];parts.append(d.read_bytes())
  z=b''.join(parts);assert hashlib.sha256(z).hexdigest()==x['delta_sha256'];raw=xor(f.read_bytes(),gzip.decompress(z));assert hashlib.sha256(raw).hexdigest()==x['bnn_sha256'];(out/f'RESEARCH-ONLY-E068-seed{key[0]}-H{key[1]}.bnn').write_bytes(raw)
 print('exact portable restored',len(r['recipes']))
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--e065-dir',type=Path,required=True);a.add_argument('--create',action='store_true');a.add_argument('--deltas',type=Path,default=P/'PORTABLE-DELTAS');a.add_argument('--out',type=Path,default=P/'restored');q=a.parse_args();create(q.e065_dir)if q.create else restore(q.e065_dir,q.deltas,q.out)
