"""CPU-only planning tests; no data gate construction or training."""
import ast,pathlib
p=pathlib.Path(__file__).with_name('gen17_warmtrain_v5.py')
tree=ast.parse(p.read_text());needed={'need','choose_batch','milestones'}
ns={};exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in needed],type_ignores=[]),str(p),'exec'),ns)
b=ns['choose_batch'];m=ns['milestones']
for rows,batch in [(2048,256),(7848,256),(16000,512),(41700,2048),(100000,4096)]:
 assert b(rows)==batch and rows//batch>=8
 for epochs in (2,4,8):
  s=rows//batch;M=m(s,epochs);assert M[0]<M[1] and M[-1]==s*epochs and len(set(M))==len(M)
assert b(7848,512)==512
for rows,requested in [(7848,4096),(1024,0),(7848,999)]:
 try:b(rows,requested)
 except ValueError:pass
 else:raise AssertionError((rows,requested))
# Gate body and trainer source pins retained: only extra transitive dependencies.
old=ast.parse(p.with_name('gen17_warmtrain_v4.py').read_text())
def fn(t,n):return ast.dump(next(x for x in t.body if isinstance(x,ast.FunctionDef) and x.name==n),include_attributes=False)
assert fn(old,'gate')==fn(tree,'gate')
print('PASS: independent schedule fixture, batch undersizing rejection, gate function unchanged')
