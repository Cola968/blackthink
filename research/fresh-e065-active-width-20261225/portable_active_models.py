"""Lossless portable E065 models from already backed-verified paired E062 wide BNNs.
Generate known heterogeneous FT columns deterministically, delta only any actual
differences from that predicted grid. No data needed, no training or release.
"""
import argparse,gzip,hashlib,json,sys
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
import struct
def decompose(raw):
 head=raw[:128];v=struct.unpack_from('<4sIIIIIIIiiiIQ',head);assert v[0]==b'BTNN' and v[3]==3 and v[4]==6144 and v[10]==400 and v[11]==1;H=v[5];body=raw[128:];assert len(body)==(2*6144+34)*H+32
 assert hashlib.sha256(head[:56]+head[88:120]+body).digest()==head[56:88]
 off=6144*H*2;w0=np.frombuffer(body[:off],'<i2').reshape(6144,H);b0=np.frombuffer(body[off:off+2*H],'<i2');off+=2*H;w1=np.frombuffer(body[off:off+32*H],'<i2').reshape(8,2*H);b1=body[off+32*H:];return head,H,w0,b0,w1,b1
def replace_active(raw):
 head,H,w0,b0,w1,b1=decompose(raw);assert H in (768,1024)
 rng=np.random.default_rng(202612251917)
 pair_ft=rng.integers(-4,5,(512,6144),dtype=np.int16).T[:,:H-512]
 pair_bias=rng.integers(80,177,(512,),dtype=np.int16)[:H-512]
 a=w0.copy();b=b0.copy();a[:,512:]=pair_ft;b[512:]=pair_bias
 assert not np.any(w1[:,512:H])and not np.any(w1[:,H+512:])
 body=a.tobytes()+b.tobytes()+w1.tobytes()+b1
 head=bytearray(head);head[56:88]=hashlib.sha256(head[:56]+head[88:120]+body).digest()
 return bytes(head)+body
def xor(a,b):
 assert len(a)==len(b);return np.bitwise_xor(np.frombuffer(a,'u1'),np.frombuffer(b,'u1')).tobytes()
def create(e062):
 ctrl=json.load((P.parent/'real-pilot/RESULT.json').open());cr={(x['seed'],x['width']):x for x in ctrl['results']};r=json.load((P/'RESULT.json').open());out=P/'PORTABLE-DELTAS';out.mkdir(exist_ok=True);recipes=[]
 for x in r['results']:
  key=x['seed'],x['width'];base=e062/cr[key]['bnn'];assert sha(base)==cr[key]['bnn_sha256'];expected=replace_active(base.read_bytes());target=P/'RESEARCH-ONLY-E065-runs'/x['bnn'];assert sha(target)==x['bnn_sha256'];d=gzip.compress(xor(expected,target.read_bytes()),compresslevel=9,mtime=0);name=f'seed{key[0]}-H{key[1]}.xor.gz';f=out/name;f.write_bytes(d)
  recipes.append(dict(seed=key[0],width=key[1],base_sha256=sha(base),bnn_sha256=sha(target),delta=name,delta_sha256=sha(f),delta_bytes=len(d)))
 (out/'MANIFEST.json').write_text(json.dumps(dict(scope='Research only portable E065 exact restored from corresponding existing E062 BNNs',recipes=recipes),indent=2)+'\n');print(recipes)
 restore(e062,out,P/'PORTABLE-RESTORE-VERIFIED',pathmap={k:v['bnn']for k,v in cr.items()})
def restore(e062,dest,out,pathmap=None):
 r=json.load((dest/'MANIFEST.json').open());out.mkdir(exist_ok=True)
 for x in r['recipes']:
  key=x['seed'],x['width'];base=e062/(pathmap[key]if pathmap else f'RESEARCH-ONLY-E062-seed{key[0]}-H{key[1]}.bnn')
  assert sha(base)==x['base_sha256'];f=dest/x['delta'];assert sha(f)==x['delta_sha256'];raw=xor(replace_active(base.read_bytes()),gzip.decompress(f.read_bytes()));assert hashlib.sha256(raw).hexdigest()==x['bnn_sha256'];decompose(raw);(out/f'RESEARCH-ONLY-E065-seed{key[0]}-H{key[1]}.bnn').write_bytes(raw)
 print('exact portable restored',len(r['recipes']))
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--e062-dir',type=Path,required=True);a.add_argument('--create',action='store_true');a.add_argument('--deltas',type=Path,default=P/'PORTABLE-DELTAS');a.add_argument('--out',type=Path,default=P/'restored');q=a.parse_args();create(q.e062_dir)if q.create else restore(q.e062_dir,q.deltas,q.out)
