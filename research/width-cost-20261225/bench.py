from pathlib import Path
import subprocess,json,itertools,random,statistics,math,hashlib
import numpy as np
p=Path('.').resolve();base=p.parents[1]/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn'
nets={512:base,768:p/'technical-zero-pad-H768.bnn',1024:p/'technical-zero-pad-H1024.bnn'}
fs=json.loads((p/'FIXTURES.json').read_text())['fens']; phases=('opening','mid','end')
def run(w,f,n,verify,original=False):
 b=p/'build'/('base_driver' if original else 'wide_driver')
 out=subprocess.run([str(b),str(nets[w]),str(n),str(int(verify)),'0',f['fen']],check=True,capture_output=True,text=True).stdout
 r=next(l for l in out.splitlines() if l.startswith('RESULT')).split('\t');assert int(r[1])==n and r[7]=='0',r
 return dict(width=w,phase=f['phase'],fen=f['fen'],nodes=n,verify=verify,original=original,result=r,cpu_nps=n*1e9/int(r[5]),wall_nps=n*1e9/int(r[6]))
def key(x):r=x['result'];return r[:5]+r[7:]
par=[]
for ph in phases:
 for f in [z for z in fs if z['phase']==ph][16:24]:
  rr=[run(512,f,50000,True,True)]+[run(w,f,50000,True)for w in nets]
  assert all(key(x)==key(rr[0]) for x in rr),rr
  par.extend(rr)
(p/'PARITY.json').write_text(json.dumps(par,indent=2)+'\n');print('24 FEN original512 expanded512 padded768 padded1024 exact actual50k nodes+PV+acc',flush=True)
rng=random.Random(202612251655)
panel=[f for ph in phases for f in [z for z in fs if z['phase']==ph][0:4]]
rng.shuffle(panel);orders=list(itertools.permutations(nets));records=[]
out=p/'TIMING.jsonl'
with out.open('w') as stream:
 for i,f in enumerate(panel):
  order=orders[i%6]
  rr=[run(w,f,1000000,False)for w in (order+order[::-1])]
  assert all(key(x)==key(rr[0]) for x in rr),rr
  for x in rr:stream.write(json.dumps(x)+'\n')
  stream.flush();records.append(rr);print('timing',i+1,flush=True)
res={}
for k in ('cpu_nps','wall_nps'):
 agg={w:[statistics.median(x[k] for x in rr if x['width']==w) for rr in records] for w in nets}
 r={w:np.log(np.array(agg[w])/np.array(agg[512])) for w in (768,1024)}
 gen=np.random.default_rng(202612251655)
 ix=gen.integers(0,len(panel),(10000,len(panel)))
 res[k]={'median_nps':{str(w):statistics.median(v) for w,v in agg.items()},'delta_vs512':{str(w):{'percent':float(100*np.expm1(np.mean(v))),'ci95':(100*np.expm1(np.quantile(np.mean(v[ix],axis=1),[.025,.975]))).tolist()} for w,v in r.items()},'same_width_repeat_abs_pct_median':{str(w):statistics.median(abs(100*(a/b-1))for rr in records for a,b in [[x[k] for x in rr if x['width']==w]]) for w in nets}}
report=dict(scope='technical zero-padded identical own Gen13 outputs, not trained wide nets or Elo',training_authorized=False,parity_fens=24,parity_searches=len(par),timing_fens=12,timing_searches=sum(map(len,records)),timing_nodes=sum(x['nodes']for rr in records for x in rr),network_info=json.loads((p/'PADDING.json').read_text()),result=res)
(p/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n');print(report,flush=True)
