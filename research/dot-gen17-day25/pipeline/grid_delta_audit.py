#!/usr/bin/env python3
"""Read-only BTNN payload comparison. No inference state changes or network writes."""
from pathlib import Path
import hashlib,struct,json,argparse
import numpy as np
HEADER=128
FMT='<4sIIIIIIIiiiIQ'
def sha(s): return hashlib.sha256(s).hexdigest()
def read(data):
 h=struct.unpack_from(FMT,data);magic,ver,arch,fset,nfeat,H,nb,act,qa,qb,scale,scheme,size=h
 if magic!=b'BTNN' or (ver,arch,nfeat,nb,act,qa,qb,scale)!=(2,2,6144,8,1,255,64,400) or fset not in (2,3) or scheme not in (0,1) or H<16 or H>1024 or H%16 or len(data)!=HEADER+size or size!=(2*nfeat+34)*H+32 or any(data[120:128]) or sha(data[:56]+data[88:120]+data[128:])!=data[56:88].hex():raise ValueError('invalid or incompatible BTNN')
 p=data[HEADER:];o=0;z={}
 for name,dt,n,shape in [('w0','<i2',nfeat*H,(nfeat,H)),('b0','<i2',H,(H,)),('w1','<i2',nb*2*H,(nb,2*H)),('b1','<i4',nb,(nb,))]:
  x=np.frombuffer(p,dt,n,o).reshape(shape);o+=x.nbytes;z[name]=x
 return h,z

def compare(base,cand):
 ha,a=read(base);hb,b=read(cand)
 if ha!=hb:raise ValueError('BTNN architecture/feature layout/scale incompatible')
 report={}
 for k in a:
  x=a[k].astype(np.int64);y=b[k].astype(np.int64);d=y-x;nd=np.count_nonzero(d)
  report[k]={'elements':int(x.size),'changed':int(nd),'changed_fraction':float(nd/x.size),'max_abs_grid_delta':int(abs(d).max()),'mean_abs_grid_delta_all':float(abs(d).mean()),'mean_abs_grid_delta_changed':float(abs(d[d!=0]).mean()) if nd else 0,'base_grid_range':[int(x.min()),int(x.max())],'candidate_grid_range':[int(y.min()),int(y.max())]}
  if k=='w1': report[k]['changed_by_output_bucket']=[int(np.count_nonzero(r)) for r in d]
  if k=='w0':report[k]['changed_by_king_bucket']=[int(np.count_nonzero(r)) for r in d.reshape(8,768,-1)]
 return {'architecture':ha[2],'feature_set':ha[3],'scheme':ha[11],'hidden':ha[5],'base_bnn_sha256':sha(base),'candidate_bnn_sha256':sha(cand),'base_payload_sha256':sha(base[128:]),'candidate_payload_sha256':sha(cand[128:]),'payload_identical':base[128:]==cand[128:],'files_identical':base==cand,'tensors':report,'technical_only':True,'note':'Distinct pack provenance can produce different file SHA despite identical network payload. Changed payload alone is not proof of Elo.'}

def selftest(path,n7):
 a=path.read_bytes();x=compare(a,a);assert x['payload_identical'] and x['files_identical'] and all(i['changed']==0 for i in x['tensors'].values())
 # Simulate different provenance in memory, no network file created.
 b=bytearray(a);b[88]^=1;b[56:88]=hashlib.sha256(b[:56]+b[88:120]+b[128:]).digest();x=compare(a,bytes(b));assert x['payload_identical'] and not x['files_identical']
 # Distinct output bias only, still a synthetic in-memory test (not a deployable network file).
 b[-4]^=1;b[56:88]=hashlib.sha256(b[:56]+b[88:120]+b[128:]).digest();x=compare(a,bytes(b));assert not x['payload_identical'] and x['tensors']['b1']['changed']==1 and x['tensors']['w1']['changed']==0
 for bad in [n7.read_bytes(),b[:-1]]:
  try:compare(a,bad)
  except (ValueError,struct.error):pass
  else:raise AssertionError('incompatible or corrupt network accepted')
 print('PASS: identical, provenance-only, isolated bias-delta, feature-set and checksum/size negative tests. No network file written.')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('candidate',type=Path);p.add_argument('--selftest',action='store_true');z=p.parse_args()
 if z.selftest:selftest(z.base,z.candidate)
 else:print(json.dumps(compare(z.base.read_bytes(),z.candidate.read_bytes()),indent=2,sort_keys=True))
