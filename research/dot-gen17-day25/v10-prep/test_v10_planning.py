"""No trainer launch, no weights, no data, no GPU; isolated schedule + NumPy test-double for tensor math."""
import ast, pathlib, numpy as np
P=pathlib.Path(__file__).resolve().parent; a=ast.parse((P.parent/'gen17-gpu-prep/gen17_warmtrain_v9.py').read_text());b=ast.parse((P/'gen17_warmtrain_v10.py').read_text())
def fn(tree,name):return ast.dump(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name),include_attributes=False)
for name in ('gate','setup','reference_engine_ok','init','choose_batch','require_external_metadata','mask_wdl','canon','contains','pinned'):
 assert fn(a,name)==fn(b,name),name
ns={};exec(compile(ast.Module(body=[n for n in b.body if isinstance(n,ast.FunctionDef) and n.name in {'need','milestones','checkpoint_plan','choose_batch','averaged_weights'}],type_ignores=[]),'test','exec'),ns)
for n in (2048,7848,100000,225933,500000,1000000,3524458):
 batch=ns['choose_batch'](n);steps=n//batch
 for ep in (1,2,4,8):
  p=ns['checkpoint_plan'](steps,ep);t=p['targets'];assert t==sorted(set(t)) and t[-1]==steps*ep and (steps+1)//2 in t and steps in t and p['avg3']==p['avg5'][-3:] and len(p['avg5'])==5 and all(x in t for x in p['avg5'])
  assert all(t0 in t for t0 in [i*steps for i in (1,2,4,8) if i<=ep]);assert max(np.diff(p['avg5']))-min(np.diff(p['avg5']))<=1
for ep in (0,3,16):
 try:ns['checkpoint_plan'](24,ep)
 except ValueError:pass
 else:raise AssertionError(ep)
# Tensor-compatible minimal double. Tests arithmetic and guard contracts; NOT PyTorch execution.
class Dev:type='cpu'
class Tensor:
 def __init__(self,x,dtype=np.float32):self.x=np.array(x,dtype=dtype);self.dtype=self.x.dtype;self.shape=self.x.shape;self.device=Dev()
 def to(self,dtype):return Tensor(self.x,dtype)
 def add_(self,t):self.x+=t.x;return self
 def __truediv__(self,v):return Tensor(self.x/v,self.dtype)
class Torch:
 float32=np.dtype('float32');float64=np.dtype('float64')
 @staticmethod
 def zeros_like(t,dtype):return Tensor(np.zeros_like(t.x),dtype)
 @staticmethod
 def isfinite(t):return np.isfinite(t.x)
keys=('ft.weight','b0','w1','b1');cfg={'arch':'BT-A2','hidden':512,'seed':79,'pack_manifest_sha256':'test-only'}
def run(n):
 steps=list(range(1,n+1));states=[{'model':{k:Tensor([j,2*j]) for k in keys},'config':dict(cfg),'step':j,'optimizer':{'ignore':'only weights averaged'}} for j in steps];r=ns['averaged_weights'](states,cfg,steps,Torch)
 assert r['averaged_steps']==steps and 'optimizer' not in r and r['optimizer_resume_allowed'] is False
 assert all(np.array_equal(v.x,[(n+1)/2,n+1]) for v in r['model'].values());return states,steps
for n in (3,5):run(n)
for failure in ('config','step','shape','nan','dtype','keys','duplicate'):
 states,steps=run(3)
 if failure=='config':states[0]['config']['seed']=83
 elif failure=='step':states[0]['step']=2
 elif failure=='shape':states[0]['model']['b0']=Tensor([1,2,3])
 elif failure=='nan':states[0]['model']['b0']=Tensor([np.nan,1])
 elif failure=='dtype':states[0]['model']['b0']=Tensor([1,2],np.float64)
 elif failure=='keys':states[0]['model'].pop('w1')
 else:steps[1]=steps[0]
 try:ns['averaged_weights'](states,cfg,steps,Torch)
 except ValueError:pass
 else:raise AssertionError(failure)
print('PASS: 28 bounded milestone plans; exact V9 gate/provenance/init AST identity; AVG3/AVG5 math and 7 incompatibility rejections, synthetic NumPy test-double only.')
