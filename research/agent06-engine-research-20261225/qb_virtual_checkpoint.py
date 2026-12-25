"""Read-only output quantization diagnostic. Does not export or run any chess model.
Original Gen13 and existing E071 float checkpoints only; raw output values never saved.
"""
from pathlib import Path
import hashlib,struct,json,os
os.environ['OMP_NUM_THREADS']='1';os.environ['MKL_NUM_THREADS']='1'
import torch,numpy as np
torch.set_num_threads(1)
P=Path(__file__).parent; B=P.parents[1]
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
original=B/'gen17-recovery/gen13-c0.bnn'
assert sha(original)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
raw=original.read_bytes();hdr=struct.unpack_from('<4sIIIIIIIiiiIQ',raw,0)
nf,H,nb,qa,qb=hdr[4],hdr[5],hdr[6],hdr[8],hdr[9]
assert (nf,H,nb,qa,qb)==(6144,512,8,255,64)
base=np.frombuffer(raw,'<i2',count=2*H*nb,offset=128+2*(nf+1)*H).astype(np.int64).reshape(nb,2*H)
root=B/'day25-expansion/fresh80k/RESEARCH-ONLY-E071-runs'
r=json.load((root.parent/'RESULT.json').open())
checks=[]
for d in r['results']:
 ckpath=root/f"seed{d['seed']}-arm{d['arm']}"/'trainer/checkpoint.pt'
 assert sha(ckpath)==d['checkpoint_sha256']
 ck=torch.load(ckpath,map_location='cpu',weights_only=True);assert ck['step']==368
 w=ck['model']['w1'].detach().double().numpy()
 assert w.shape==base.shape and np.isfinite(w).all()
 coarse=np.rint(w*64).astype(np.int64)
 assert np.array_equal(coarse,base)
 variants=[]
 for q in (128,256):
  refined=np.rint(w*q).astype(np.int64);delta=refined-base*(q//64)
  assert np.max(np.abs(refined))<=2*q
  variants.append({'QB':q,'changed_total':int(np.count_nonzero(delta)),
                   'changed_by_bucket':np.count_nonzero(delta,axis=1).tolist(),
                   'max_abs_delta_grid':int(np.max(np.abs(delta))),
                   'positive_count':int(np.count_nonzero(delta>0)),'negative_count':int(np.count_nonzero(delta<0)),
                   'mean_abs_delta_float':float(np.mean(np.abs(delta))/q)})
 checks.append({'seed':d['seed'],'teacher_nodes':d['arm'],'checkpoint_sha256':sha(ckpath),
                'coarse_integer_changes':int(np.count_nonzero(coarse-base)),
                'max_abs_latent_float_delta':float(np.max(np.abs(w-base/64))),
                'variants':variants})
 del ck,w
out={'scope':'virtual quantization of existing Q64-trained latent float output weights, no export/training, not a feature/evaluation or Elo claim','status':'PASS','original_sha256':sha(original),'E071_result_sha256':sha(root.parent/'RESULT.json'),'checks':checks,'limitations':'Candidate finer-grid updates trained anew may differ greatly. More changed weights alone are not quality and may cause common-mode drift; matched data/optimizer, exact export/engine tests first.'}
(P/'QB-VIRTUAL-CHECKPOINT.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
