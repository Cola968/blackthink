#!/usr/bin/env python3
"""Read-only fail-closed Blackthink BTNN checkpoint export preflight and optional post-export comparison.
No training, no optimizer updates, no export, no replacement of the pinned trainer. Real checkpoint CLI requires trusted original PT bytes, an exact SHA and PyTorch. The NumPy API can be tested independently. Never infer trained Float state by dequantizing a BNN.
"""
import argparse,hashlib,json,pathlib,re,struct,sys,numpy as np
QA,QB,SCALE=255,64,400;D=QA*QA*QB;HMAX=1024;LAYER_MAP={'ft.weight':('l0w',QA,32767),'b0':('l0b',QA,32767),'w1':('l1w',QB,128),'b1':('l1b',D,2147483647)}
class GuardError(ValueError):pass
def require(c,m):
 if not c:raise GuardError(m)
def sha(p):return hashlib.file_digest(pathlib.Path(p).open('rb'),'sha256').hexdigest()
def validate_q(q):
 require(set(q)=={'l0w','l0b','l1w','l1b'},'unexpected integer arrays');w0=q['l0w'];require(w0.ndim==2,'bad feature matrix');nf,H=w0.shape;require(nf in (768,6144) and 16<=H<=HMAX and H%16==0,'bad architecture');require(q['l0b'].shape==(H,) and q['l1w'].shape==(8,2*H) and q['l1b'].shape==(8,),'bad integer layer shapes');
 # Comparisons avoid np.abs(INT64_MIN) overflow. Arithmetic below only after all ranges proved.
 for layer,limit in [('l0w',32767),('l0b',32767),('l1w',128),('l1b',2147483647)]:
  a=q[layer];require(np.issubdtype(a.dtype,np.signedinteger) and np.all(a>=-limit) and np.all(a<=limit),f'{layer}: integer range violation')
 require(np.all(np.abs(q['l0b'].astype(np.int64))+40*np.abs(w0.astype(np.int64)).max(axis=0)<=32767),'accumulator overflow bound violated');return nf,H

def check_arrays(state):
 require(set(state)==set(LAYER_MAP),'unsupported model state; virtual models require verified folding before ordinary export')
 w0=np.asarray(state['ft.weight']);require(w0.ndim==2,'bad feature weight shape');nf,H=w0.shape[0]-1,w0.shape[1];require(nf in (768,6144) and 16<=H<=HMAX and H%16==0,'bad feature width');require(np.asarray(state['b0']).shape==(H,) and np.asarray(state['w1']).shape==(8,2*H) and np.asarray(state['b1']).shape==(8,),'bad layer shape')
 q={}
 for key,(layer,scale,limit) in LAYER_MAP.items():
  a=np.asarray(state[key]);require(np.issubdtype(a.dtype,np.floating),f'{key}: expected original Float tensor array');require(np.isfinite(a).all(),f'{key}: nonfinite Float value BEFORE quantization');v=a.astype(np.float64,copy=False)
  if key=='ft.weight':require(np.all(v[-1]==0),f'{key}: padding row nonzero');v=v[:-1]
  with np.errstate(over='ignore',invalid='ignore'):
   rounded=np.rint(v*scale)
  require(np.isfinite(rounded).all(),f'{key}: nonfinite scaled value BEFORE integer cast');require(np.all(rounded>=-limit) and np.all(rounded<=limit),f'{key}: rounded value out of range BEFORE integer cast');q[layer]=rounded.astype(np.int64)
 validate_q(q);return q

def read_export(path):
 p=pathlib.Path(path);n=p.stat().st_size;require(128<=n<=128+(2*6144+34)*HMAX+32,'bad BNN size');b=p.read_bytes();magic,ver,arch,fset,nf,H,nb,act,qa,qb,scale,scheme,plen=struct.unpack_from('<4sIIIIIIIiiiIQ',b,0);require(magic==b'BTNN' and nb==8 and act==1 and (qa,qb,scale)==(QA,QB,SCALE),'bad BNN header');require((ver,arch,fset,nf,scheme)==(1,1,1,768,0) or (ver==2 and arch==2 and fset in (2,3) and nf==6144 and scheme in (0,1)),'unsupported version/feature set/scheme');require(16<=H<=HMAX and H%16==0 and plen==(2*nf+34)*H+32 and n==128+plen and b[120:128]==bytes(8),'bad BNN dimensions/reserved bytes');require(hashlib.sha256(b[:56]+b[88:120]+b[128:]).digest()==b[56:88],'BNN checksum mismatch');q={};i=128
 for k,count,typ,shape in [('l0w',nf*H,'<i2',(nf,H)),('l0b',H,'<i2',(H,)),('l1w',16*H,'<i2',(8,2*H)),('l1b',8,'<i4',(8,))]:
  a=np.frombuffer(b,dtype=typ,count=count,offset=i);i+=a.nbytes;q[k]=a.reshape(shape).astype(np.int64)
 require(i==n,'bad BNN payload');validate_q(q);return q,{'sha256':hashlib.sha256(b).hexdigest(),'feature_set':fset,'scheme':scheme,'hidden':H,'internal_checksum':b[56:88].hex()}

def verify_export(expected,path,feature_set,scheme):
 validate_q(expected);actual,meta=read_export(path);require((meta['feature_set'],meta['scheme'])==(feature_set,scheme),'BNN architecture/scheme mismatch');
 for k in expected: require(np.array_equal(expected[k],actual[k]),f'BNN layer {k} differs from actual Float checkpoint quantization')
 return {'payload_arrays_verified':4,**meta}

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--checkpoint',type=pathlib.Path,required=True);ap.add_argument('--checkpoint-sha',required=True);ap.add_argument('--bnn',type=pathlib.Path);ap.add_argument('--report',type=pathlib.Path);a=ap.parse_args();require(re.fullmatch('[0-9a-f]{64}',a.checkpoint_sha) is not None,'expected complete lowercase SHA-256');require(sha(a.checkpoint)==a.checkpoint_sha,'checkpoint bytes do not match pin');
 try:import torch
 except ImportError as e:raise GuardError('PyTorch absent: actual genuine Float checkpoint not validated') from e
 c=torch.load(a.checkpoint,map_location='cpu',weights_only=True);require(isinstance(c,dict) and isinstance(c.get('model'),dict) and isinstance(c.get('config'),dict),'bad checkpoint schema');state=c['model'];require(set(state)==set(LAYER_MAP),'unsupported model state (unfolded virtual features or unknown keys)');arrays={}
 for k,t in state.items():require(isinstance(t,torch.Tensor) and t.is_floating_point(),f'{k}: expected actual floating tensor');arrays[k]=t.detach().cpu().double().numpy()
 q=check_arrays(arrays);cfg=c['config'];arch=cfg.get('arch');feature_set={'BT-A1':1,'BT-A2':2,'BT-A3':3}.get(arch);require(feature_set is not None,'unknown checkpoint arch');scheme=cfg.get('bucket_scheme',0);nf,H=validate_q(q);require((feature_set==1 and nf==768 and scheme==0) or (feature_set in (2,3) and nf==6144 and scheme in (0,1)),'checkpoint architecture/feature layout invalid');require(cfg.get('hidden')==H,'checkpoint hidden width mismatch');
 result={'status':'READONLY_PREFLIGHT_PASS','checkpoint_sha256':a.checkpoint_sha,'torch_version':str(torch.__version__),'feature_set':feature_set,'scheme':scheme,'hidden':H,'step':c.get('step'),'original_float_verified_finite_and_range_safe':True,'integer_layer_summary':{k:{'shape':list(v.shape),'min':int(v.min()),'max':int(v.max())} for k,v in q.items()},'training_authorized':False}
 if a.bnn:result['post_export']=verify_export(q,a.bnn,feature_set,scheme)
 text=json.dumps(result,indent=2,sort_keys=True)
 if a.report:
  with a.report.open('x') as out:out.write(text+'\n')
 print(text)
if __name__=='__main__':
 try:main()
 except (GuardError,OSError,RuntimeError,ValueError) as e:print('PREFLIGHT REJECTED:',e,file=sys.stderr);raise SystemExit(2)
