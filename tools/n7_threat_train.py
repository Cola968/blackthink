"""Experimental 32->8 integer threat residual, with frozen own base NNUE.
Never fit dev504/515/holdout. Owner must supply already reconciled independent
human pack metadata and canonical exclusion keys locally; this script does not
prove the original PGN provenance, teacher quality, or mirror normalization.
"""
import argparse,csv,hashlib,json
from pathlib import Path
import numpy as np
SEED=20261215
CAP=96
N=32
H=8
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
 with p.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def keyed(rows):
 d={}
 for r in rows:
  k=int(r['case'])
  if k in d:raise ValueError('duplicate case')
  d[k]=r
 return d
def core(x,raw,y,tr):
 rng=np.random.default_rng(SEED)
 # Fixed architecture/recipe, no suite-guided tuning or best-epoch selection.
 w=rng.normal(0,.15,(N,H));b=np.full(H,.5);v=rng.normal(0,.2,H);c=np.array([0.])
 pars=[w,b,v,c];m=[np.zeros_like(p) for p in pars];s=[np.zeros_like(p) for p in pars]
 step=0;target=np.clip(y-raw,-CAP,CAP); inds=np.flatnonzero(tr)
 for _ in range(24):
  for ids in np.array_split(rng.permutation(inds),max(1,(len(inds)+127)//128)):
   z=x[ids]@w+b;h=np.clip(z,0,15.875);pred=h@v+c[0]
   e=(np.clip(pred,-CAP,CAP)-target[ids])/len(ids)
   e*=((pred>-CAP)&(pred<CAP))
   dz=e[:,None]*v[None,:]*((z>0)&(z<15.875))
   grads=[x[ids].T@dz+1e-4*w,dz.sum(axis=0),h.T@e+1e-4*v,np.array([e.sum()])]
   step+=1
   for i,(p,g) in enumerate(zip(pars,grads)):
    m[i]=.9*m[i]+.1*g;s[i]=.999*s[i]+.001*g*g
    p-=.025*(m[i]/(1-.9**step))/(np.sqrt(s[i]/(1-.999**step))+1e-8)
 # Exact integer export and inference, matching native clamp and truncate.
 wi=np.clip(np.rint(w.T*8),-1024,1024).astype(np.int64)
 bi=np.clip(np.rint(b*8),-1024,1024).astype(np.int64)
 vi=np.clip(np.rint(v*8),-4096,4096).astype(np.int64)
 ci=int(np.clip(np.rint(c[0]*64),-6144,6144))
 iq=np.clip(np.trunc((np.clip(x.astype(np.int64)@wi.T+bi,0,127)@vi+ci)/64),-CAP,CAP)
 fp=np.clip(np.clip(x@w+b,0,15.875)@v+c[0],-CAP,CAP)
 # Compare against a calibration-only control fitted on the SAME rows.
 cal_coef=np.linalg.lstsq(np.column_stack([raw[tr],np.ones(tr.sum())]),y[tr],rcond=None)[0]
 cal=raw*cal_coef[0]+cal_coef[1]
 def metrics(pred,mask):
  e=pred[mask]-y[mask]
  return dict(n=int(mask.sum()),mae_cp=float(np.mean(abs(e))),rmse_cp=float(np.sqrt(np.mean(e*e))),ge150=float(np.mean(abs(e)>=150)))
 r={name:{k:metrics(p,mask) for k,p in [('raw',raw),('calibration',cal),('float',np.clip(raw+fp,-20000,20000)),('integer',np.clip(raw+iq,-20000,20000))]} for name,mask in [('train',tr),('val',~tr)]}
 r['quantization_mae_cp']=float(np.mean(abs(fp-iq)))
 score=r['val'];passed=all(score['integer'][m]<.995*score[control][m] for m in ['mae_cp','rmse_cp'] for control in ['raw','calibration'])
 return (wi,bi,vi,ci),r,passed
def selftest():
 rng=np.random.default_rng(42);x=rng.integers(0,4,(4000,N)).astype(float);raw=rng.normal(0,60,len(x));y=raw+12*x[:,0]-11*x[:,16]+4*x[:,15];tr=np.arange(len(x))<3000
 _,metrics,passed=core(x,raw,y,tr)
 assert passed,metrics
 print(json.dumps({'status':'PASS_SYNTHETIC_TRAINER_ONLY','metrics':metrics},indent=2))
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--selftest',action='store_true')
 for a in ('features','metadata','excluded','base-net','output','report'):ap.add_argument('--'+a,type=Path)
 args=ap.parse_args()
 if args.selftest:return selftest()
 if any(getattr(args,k) is None for k in ('features','metadata','excluded','base_net','output','report')):ap.error('all data paths required')
 if args.output.exists() or args.report.exists():raise ValueError('do not overwrite existing outputs')
 image=args.base_net.read_bytes()
 if len(image)<128 or hashlib.sha256(image[:56]+image[88:]).digest()!=image[56:88]:raise ValueError('base net checksum failed')
 checksum=image[56:88].hex()
 f,m=keyed(read(args.features)),keyed(read(args.metadata))
 if not f or f.keys()!=m.keys():raise ValueError('metadata and feature ID mismatch')
 ids=sorted(f)
 if any(f[i]['base_checksum']!=checksum for i in ids):raise ValueError('mismatched base net')
 if any(m[i]['split'] not in ('train','val') for i in ids):raise ValueError('only train/val allowed')
 tr=np.array([m[i]['split']=='train' for i in ids])
 if tr.sum()<1000 or (~tr).sum()<300:raise ValueError('too few train/val positions')
 exc=read(args.excluded)
 if not exc:raise ValueError('canonical exclusion file is empty')
 for field in ('game_id','position_key'):
  a={m[i][field] for i,t in zip(ids,tr) if t};b={m[i][field] for i,t in zip(ids,tr) if not t}
  excluded={r.get(field,'') for r in exc}-{''}
  if '' in a|b or a&b or (a|b)&excluded:raise ValueError('split/exclusion overlap '+field)
 if any(not r.get('position_key') for r in exc):raise ValueError('exclusion keys incomplete')
 x=np.array([[float(f[i]['f'+str(j)]) for j in range(N)] for i in ids])
 raw=np.array([float(f[i]['static_cp']) for i in ids]);y=np.array([float(m[i]['teacher_cp']) for i in ids])
 if not np.isfinite(np.r_[x.ravel(),y,raw]).all() or np.any(x<0) or np.any(x>16) or np.any(x!=np.trunc(x)) or np.any(abs(y)>20000) or np.any(abs(raw)>20000):raise ValueError('invalid data')
 (w,b,v,c),metrics,passed=core(x,raw,y,tr)
 report={'status':'OFFLINE_VAL_GATE_PASS' if passed else 'NO_EXPORT_VAL_GATE_FAIL','seed':SEED,'base_checksum':checksum,'sha256':{str(p):digest(p) for p in [args.features,args.metadata,args.excluded,args.base_net]},'metrics':metrics,'limitations':'Upstream data provenance, canonical keys and sealed-suite exclusion must have been verified independently; validation is teacher agreement, not strength. Experimental only.'}
 if passed:
  with args.output.open('x') as out:
   out.write(f'BTTHREAT1 {checksum} {N} {H}\n')
   for j in range(H):out.write(' '.join(map(str,[b[j],v[j],*w[j]]))+'\n')
   out.write(str(c)+'\n')
  report['model_sha256']=digest(args.output)
 args.report.write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()
