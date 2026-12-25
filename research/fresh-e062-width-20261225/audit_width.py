from pathlib import Path
import json,sys,numpy as np,hashlib
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P.parent/'tools'));import nnue_export as ex
def sha(f):return hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
r=json.load((P/'RESULT.json').open());assert r['status']=='FRESH_ONLY_WIDTH_BNNS_EXPORTED'
q={}
for a in r['results']:
 f=P/'RESEARCH-ONLY-E062-runs'/a['bnn'];assert sha(f)==a['bnn_sha256'];q[a['seed'],a['width']]=ex.read_btnn(f)
out=[]
for seed in (79,83):
 base=q[seed,512]
 for H in (768,1024):
  n=q[seed,H];diff={k:int(np.count_nonzero(a!=b))for k,a,b in [('w0',base.w0,n.w0[:,:512]),('b0',base.b0,n.b0[:512]),('w1-stm',base.w1[:,:512],n.w1[:,:512]),('w1-nstm',base.w1[:,512:],n.w1[:,H:H+512]),('b1',base.b1,n.b1)]}
  extra=int(np.count_nonzero(n.w1[:,512:H])+np.count_nonzero(n.w1[:,H+512:]));active=(np.any(base.w1[:,:512]!=0,axis=0)|np.any(base.w1[:,512:]!=0,axis=0))
  active_diff=int(np.count_nonzero((base.w0!=n.w0[:,:512])[:,active])+np.count_nonzero((base.b0!=n.b0[:512])[active]))
  d=dict(seed=seed,width=H,base_grid_differences=diff,extra_output_nonzero=extra,active_channel_ft_bias_differences=active_diff,exact_integer_function_identity=(extra==active_diff==diff['w1-stm']==diff['w1-nstm']==diff['b1']==0),q3='actual export gates passed')
  out.append(d);print(d,flush=True)
(P/'WIDTH-INTEGER-FUNCTION-AUDIT.json').write_text(json.dumps(dict(scope='Mathematical quantized function identity when active channel and output weights+bias match, additional output weights zero. Does not imply time-search equivalence or speed gain.',result_sha256=sha(P/'RESULT.json'),comparisons=out),indent=2)+'\n')
