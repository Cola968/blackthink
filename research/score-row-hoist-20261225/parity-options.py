import json,pathlib,subprocess
p=pathlib.Path('.').resolve();ref=p.parents[1]/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';assert ref.exists()
fens=json.loads((p/'FIXTURES.json').read_text())['fens']; subset=[]
for phase in ('opening','mid','end'): subset +=[x for x in fens if x['phase']==phase][:24]
def run(b,f,n,diag):
 proc=subprocess.run([str(p/'build'/b),str(ref),str(n),str(diag),'0',f['fen']],capture_output=True,text=True,timeout=60,check=True)
 a=next(l for l in proc.stdout.splitlines() if l.startswith('RESULT')).split('\t')
 assert a[7]=='0'
 return a[:5]+a[7:]
with (p/'build/PARITY-options.jsonl').open('w') as o:
 for n,d,seq in [(20000,0,subset[:8]+subset[24:32]+subset[48:56]),(5000,1,[])]:
  for f in seq:
   a=run('base_options_driver',f,n,d);b=run('cand_options_driver',f,n,d)
   print(json.dumps({'id':f['id'],'phase':f['phase'],'requested':n,'diag':d,'a':a,'b':b,'pass':a==b}),file=o,flush=True)
   assert a==b,(f,a,b)
print('PASS',len(subset),'+24')
