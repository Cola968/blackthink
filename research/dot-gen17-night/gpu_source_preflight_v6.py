#!/usr/bin/env python3
"""Read-only pinned GEN17 source and optimizer-step preflight; NOT a gate or training action."""
import argparse, ast, hashlib, json, pathlib
p=argparse.ArgumentParser();p.add_argument('--tools',type=pathlib.Path,required=True);p.add_argument('--wrapper',type=pathlib.Path,required=True);p.add_argument('--train-rows',type=int,required=True);p.add_argument('--epochs',type=int,choices=(2,4,8),default=4);p.add_argument('--out',type=pathlib.Path,required=True)
a=p.parse_args()
assert a.train_rows>=256 and not a.out.exists()
sha=lambda f:hashlib.file_digest(open(f,'rb'),'sha256').hexdigest()
wrapper_sha=sha(a.wrapper)
assert wrapper_sha=='445b7aac403a20794ceabc3bed042700c1ec70a793edb0433ebae43812cb5559'
tree=ast.parse(a.wrapper.read_text())
pins=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SOURCE' for t in n.targets))
# Exactly the transitive active V4 path, including CUDA power guard and pack metadata.
pins.update({'nnue_data.py':'245c0d4c46c121b5607221a51c3ac36a0e4eb51f3c2b605da04016afce022df1','n7_power.py':'13ce8f56a11c724100e6f6475a728d915305a2d71002942d7faa7f326d387f6d'})
for name,expected in pins.items():
 f=a.tools/name;assert f.is_file() and sha(f)==expected, f'tool identity mismatch {name}'
def flags(path):
 return {n.args[0].value for n in ast.walk(ast.parse(path.read_text())) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='add_argument' and n.args and isinstance(n.args[0],ast.Constant) and isinstance(n.args[0].value,str)}
trainer={'--pack','--out','--arch','--bucket-scheme','--hidden','--epochs','--batch','--lr','--lr-final-ratio','--wdl-lambda','--seed','--device','--owner-approved-gpu','--qat','--init-checkpoint','--save-best','--save-every-epoch','--checkpoint-every','--log-every','--warmup-steps','--ema','--early-stop-patience','--stop-after-steps'}
exporter={'--run','--pack','--out','--report','--checkpoint','--engine'}
assert trainer<=flags(a.tools/'nnue_train.py') and exporter<=flags(a.tools/'nnue_export.py')
ns={};exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in {"need","choose_batch","milestones"}],type_ignores=[]),str(a.wrapper),"exec"),ns);batch=ns["choose_batch"](a.train_rows);steps=a.train_rows//batch
stages=sorted({max(1,(steps+1)//2),*(k*steps for k in (1,2,4,8) if k<=a.epochs)})
report={'status':'SOURCE_PREFLIGHT_PASS_NOT_TRAINING_AUTHORIZATION','training_authorized':False,'wrapper_sha256':wrapper_sha,'source_pins':pins,'trainer_required_flags':sorted(trainer),'exporter_required_flags':sorted(exporter),'train_rows_example':a.train_rows,'batch':batch,'epochs':a.epochs,'steps_per_epoch':steps,'total_steps':steps*a.epochs,'full_batch_exposures':steps*batch*a.epochs,'rows_remainder_per_epoch':a.train_rows%batch,'unique_milestone_steps':stages,'half_and_first_epoch_coincide':steps==1,'requires_actual_GPU_run_and_gates':True}
a.out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(sha(a.out))
