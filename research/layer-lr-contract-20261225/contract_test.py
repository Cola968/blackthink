"""AST-extracted pure helper contract tests only, no Torch, no training or real data."""
import ast,math,types,hashlib,copy,json
from pathlib import Path
src=Path('nnue_train-proposal.py').read_text();tree=ast.parse(src)
base=Path('../../gen17-pipeline-audit-20261225/tools/nnue_train.py').read_text();assert hashlib.sha256(base.encode()).hexdigest()=='9124618d4aef50fb2e74b1912df9ebd114775e4d8b9f0b0c3e5777fe6c6e9505'
names={'output_weight_multiplier','layer_optimizer_params','validate_layer_optimizer_state','set_layer_lr','lr_at','lr_scaled'}
ns={'math':math}
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name in names],type_ignores=[]),'helpers','exec'),ns)
m=ns['output_weight_multiplier'];params=ns['layer_optimizer_params'];check=ns['validate_layer_optimizer_state'];setlr=ns['set_layer_lr'];schedule=ns['lr_scaled']
cnt=0
def ok(x):
 global cnt
 assert x
 cnt+=1
def reject(fn):
 global cnt
 try:fn()
 except (ValueError,RuntimeError,KeyError):cnt+=1
 else:raise AssertionError('not rejected')
a=types.SimpleNamespace(qat=True,init_checkpoint='existing',load_init_optimizer=False,freeze_teacher_hidden=0,virtual_features=False,residual=False,arch=2,hidden=512)
ok(m(a)==1.0)
for x in (1,2,4):a.output_weight_lr_multiplier=x;ok(m(a)==x)
for x in (0,-1,4.01,float('nan'),float('inf')):a.output_weight_lr_multiplier=x;reject(lambda:m(a))
a.output_weight_lr_multiplier=2
for k,v in [('qat',False),('init_checkpoint',None),('load_init_optimizer',True),('freeze_teacher_hidden',256),('virtual_features',True),('residual',True),('arch',3),('hidden',768)]:
 b=copy.copy(a);setattr(b,k,v);reject(lambda:m(b))
net=types.SimpleNamespace(ft=types.SimpleNamespace(weight='ft'),b0='b0',w1='w1',b1='b1',virtual=False)
ok(params(net,1)==['ft','b0','w1','b1'])
net.virtual=True;net.vft='vft';ok(params(net,1)==['ft','b0','w1','b1','vft']);net.virtual=False
g=params(net,2);ok(g==[{'params':['ft','b0','b1'],'bt_output_lr_multiplier':1.0},{'params':['w1'],'bt_output_lr_multiplier':2}])
state={'param_groups':g};check(state,2);ok(True)
reject(lambda:check(state,3));reject(lambda:check({'param_groups':[{'params':['ft','b0','w1','b1']}]},2))
reject(lambda:check({'param_groups':list(reversed(g))},2))
for step in (0,1,7,8,479,480):
 for plateau in (1,.5,.25):
  x=plateau*schedule(step,480,3e-5,.1,8)
  default=[{}];setlr(default,x);ok(default[0]['lr']==x)
  setlr(g,x);ok(g[0]['lr']==x and g[1]['lr']==2*x)
# Actual legacy schedule helper source byte-identical.
for name in ('lr_at','lr_scaled'):
 before=next(n for n in ast.parse(base).body if isinstance(n,ast.FunctionDef)and n.name==name)
 after=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name==name)
 ok(ast.dump(before)==ast.dump(after))
# Existing gate callsite remains unchanged; no trainer import, no model construction.
for name in ('require_power_limit',):
 before=next(n for n in ast.parse(base).body if isinstance(n,ast.FunctionDef)and n.name==name)
 after=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name==name)
 ok(ast.dump(before)==ast.dump(after))
print(json.dumps({'checks_passed':cnt,'torch_imported':False,'trainer_executed':False,'real_training':False,'data_gate_passed':False,'proposal_only':True},indent=2))
