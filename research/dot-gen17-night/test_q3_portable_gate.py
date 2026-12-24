import ast,pathlib,types
p=pathlib.Path(__file__).with_name('gen17_warmtrain_v6.py')
t=ast.parse(p.read_text());prior=ast.parse(p.with_name('gen17_warmtrain_v5.py').read_text())
def fn(tree,n):return ast.dump(next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name==n),include_attributes=False)
assert fn(prior,'gate')==fn(t,'gate')
import gen17_warmtrain_v6 as g
z=types.SimpleNamespace(engine=p.with_name('q3-max-portable'),engine_sha=g.PORTABLE_ENGINE,portable_parity=p.with_name('Q3-PORTABLE-PARITY.json'))
assert g.reference_engine_ok(z,{})
for k,v in [('portable_parity',None),('engine_sha','0'*64)]:
 bad=types.SimpleNamespace(**vars(z));setattr(bad,k,v)
 try:g.reference_engine_ok(bad,{})
 except ValueError:pass
 else:raise AssertionError(k)
print('PASS: original strict data gate unchanged, pinned portable reference and runtime smoke pass, wrong pin and missing receipt fail')
