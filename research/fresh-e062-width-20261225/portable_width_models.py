"""E062 compact portable research-only BNN restoration from exact own original A3.
create: local research path only; restore: portable all six without torch/train/raw data.
"""
import argparse,gzip,hashlib,json,struct
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
ORIGINAL='1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9'
def decompose(raw):
 head=raw[:128];v=struct.unpack_from('<4sIIIIIIIiiiIQ',head);assert v[0]==b'BTNN' and v[3]==3 and v[4]==6144 and v[10]==400 and v[11]==1;H=v[5];body=raw[128:];assert len(body)==(2*6144+34)*H+32
 assert hashlib.sha256(head[:56]+head[88:120]+body).digest()==head[56:88]
 off=6144*H*2;w0=np.frombuffer(body[:off],'<i2').reshape(6144,H);b0=np.frombuffer(body[off:off+2*H],'<i2');off+=2*H;w1=np.frombuffer(body[off:off+32*H],'<i2').reshape(8,2*H);b1=body[off+32*H:];return head,H,w0,b0,w1,b1
def expand(raw,H):
 head,h,w0,b0,w1,b1=decompose(raw);assert h==512 and H in (768,1024)
 a=np.zeros((6144,H),'<i2');a[:,:512]=w0
 b=np.full(H,128,'<i2');b[:512]=b0
 c=np.zeros((8,2*H),'<i2');c[:,:512]=w1[:,:512];c[:,H:H+512]=w1[:,512:]
 body=a.tobytes()+b.tobytes()+c.tobytes()+b1
 head=bytearray(head);struct.pack_into('<I',head,4,3);struct.pack_into('<I',head,8,3);struct.pack_into('<I',head,20,H);struct.pack_into('<Q',head,48,len(body));head[56:88]=hashlib.sha256(head[:56]+head[88:120]+body).digest()
 return bytes(head)+body
def xor(a,b):
 assert len(a)==len(b);return np.bitwise_xor(np.frombuffer(a,'u1'),np.frombuffer(b,'u1')).tobytes()
def create(original):
 assert sha(original)==ORIGINAL;r=json.load((P/'RESULT.json').open());out=P/'PORTABLE-DELTAS';out.mkdir(exist_ok=True)
 actual={(x['seed'],x['width']):(P/'RESEARCH-ONLY-E062-runs'/x['bnn']).read_bytes() for x in r['results']}
 recipes=[]
 # Try smaller cross-seed anchor for second narrow.
 for seed,H in sorted(actual):
  raw=actual[seed,H];options=[('original',original.read_bytes())]if H==512 else [(f'seed{seed}-H512-neutral-widen',expand(actual[seed,512],H))]
  if H==512 and seed==83:options.append(('seed79-H512',actual[79,512]))
  best=min(((label,gzip.compress(xor(base,raw),compresslevel=9,mtime=0))for label,base in options),key=lambda q:len(q[1]))
  label,z=best;name=f'seed{seed}-H{H}.xor.gz';f=out/name;f.write_bytes(z)
  recipes.append(dict(seed=seed,width=H,base=label,delta=name,delta_sha256=sha(f),delta_bytes=len(z),bnn_sha256=hashlib.sha256(raw).hexdigest()))
 (out/'MANIFEST.json').write_text(json.dumps(dict(original_sha256=ORIGINAL,scope='Private research only',recipes=recipes),indent=2)+'\n');print(recipes)
 restore(original,out,P/'PORTABLE-RESTORE-VERIFIED')
def restore(original,dest,out):
 assert sha(original)==ORIGINAL;r=json.load((dest/'MANIFEST.json').open());assert r['original_sha256']==ORIGINAL;models={};out.mkdir(exist_ok=True)
 for x in r['recipes']:
  seed,H=x['seed'],x['width'];base=x['base']
  if base=='original':a=original.read_bytes()
  elif base=='seed79-H512':a=models[79,512]
  else:assert base==f'seed{seed}-H512-neutral-widen';a=expand(models[seed,512],H)
  f=dest/x['delta'];parts=sorted(dest.glob(f.name+'.part*'));z=f.read_bytes() if f.exists() else b''.join(p.read_bytes() for p in parts);assert hashlib.sha256(z).hexdigest()==x['delta_sha256']
  raw=xor(a,gzip.decompress(z));assert hashlib.sha256(raw).hexdigest()==x['bnn_sha256'];decompose(raw)
  models[seed,H]=raw;(out/f'RESEARCH-ONLY-E062-seed{seed}-H{H}.bnn').write_bytes(raw)
 print('exact portable restored',len(models))
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--original',required=True,type=Path);a.add_argument('--create',action='store_true');a.add_argument('--deltas',type=Path,default=P/'PORTABLE-DELTAS');a.add_argument('--out',type=Path,default=P/'restored');q=a.parse_args();create(q.original) if q.create else restore(q.original,q.deltas,q.out)
