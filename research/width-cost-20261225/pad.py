from pathlib import Path
import numpy as np,struct,hashlib,json
p=Path('.');net=p.parents[1] if False else Path('../../compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn')
raw=net.read_bytes();sha=lambda a:hashlib.sha256(a).hexdigest();assert sha(raw)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
assert hashlib.sha256(raw[:56]+raw[88:120]+raw[128:]).digest()==raw[56:88]
v,arch,feat,nf,h,bucket,act,qa,qb,scale,flags=struct.unpack_from('<11I',raw,4)
assert (v,arch,feat,nf,h,bucket,act,qa,qb,scale,flags)==(2,2,2,6144,512,8,1,255,64,400,1)
a=np.frombuffer(raw,'<i2',count=nf*h,offset=128).reshape(nf,h)
b=np.frombuffer(raw,'<i2',count=h,offset=128+nf*h*2)
c=np.frombuffer(raw,'<i2',count=bucket*2*h,offset=128+nf*h*2+h*2).reshape(bucket,2,h)
bias=raw[-32:];m={}
for w in (768,1024):
 A=np.pad(a,((0,0),(0,w-h)));B=np.pad(b,(0,w-h));C=np.pad(c,((0,0),(0,0),(0,w-h)))
 assert np.array_equal(A[:,:h],a) and np.array_equal(B[:h],b) and np.array_equal(C[:,:,:h],c) and not A[:,h:].any() and not B[h:].any() and not C[:,:,h:].any()
 payload=A.astype('<i2').tobytes()+B.astype('<i2').tobytes()+C.astype('<i2').tobytes()+bias
 header=bytearray(raw[:128]);struct.pack_into('<I',header,20,w);struct.pack_into('<Q',header,48,len(payload))
 # Mark technical derivative provenance, never the original trained checkpoint.
 header[88:120]=hashlib.sha256(f'blackthink technical zero padding Gen13 H{w}; not trained'.encode()).digest()
 header[56:88]=hashlib.sha256(header[:56]+header[88:120]+payload).digest()
 out=bytes(header)+payload;fn=p/f'technical-zero-pad-H{w}.bnn';fn.write_bytes(out);m[str(w)]={'sha256':sha(out),'bytes':len(out),'weights_preserved':True,'new_channels_all_zero':True,'training_authorized':False}
(p/'PADDING.json').write_text(json.dumps(m,indent=2)+'\n');print(m)
