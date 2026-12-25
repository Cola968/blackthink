"""CPU-only planning and compatibility checks; never starts training."""
import ast, pathlib
p=pathlib.Path(__file__).with_name('gen17_warmtrain_v8.py')
a=ast.parse(p.with_name('gen17_warmtrain_v7.py').read_text()); b=ast.parse(p.read_text())
def fn(tree,name):
    return ast.dump(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name),include_attributes=False)
for f in ['gate','setup','reference_engine_ok','init','choose_batch']:
    assert fn(a,f)==fn(b,f),f
ns={}
exec(compile(ast.Module(body=[n for n in b.body if isinstance(n,ast.FunctionDef) and n.name in {'need','milestones','choose_batch'}],type_ignores=[]),'test','exec'),ns)
for n in [2048,7848,100000,225933,500000,1000000]:
    batch=ns['choose_batch'](n);steps=n//batch;M=ns['milestones'](steps,1)
    assert M[0]<M[1]<M[2]==steps and steps*batch<=n
    print(n,batch,M,[m*batch for m in M])
for ep in [0,2,4,8]:
    try:ns['milestones'](24,ep)
    except ValueError:pass
    else:raise AssertionError(ep)
assert "names=[x['file'] for x in achieved]" in p.read_text()
print('PASS: unchanged gate, setup, engine validation and initialization; one-epoch bounded schedule + milestone Q3 export')
