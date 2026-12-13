"""Read-only benchmark of selected-replay label policies; no training approval."""
import argparse,concurrent.futures,json,subprocess,time,statistics
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
for k in ('engine','net','plan'):p.add_argument('--'+k,type=lambda x:Path(x).resolve(),required=True)
p.add_argument('--offset',type=int,default=0);p.add_argument('--games',type=int,default=8);p.add_argument('--workers',type=int,default=4);p.add_argument('--hash',type=int,default=32)
p.add_argument('--teacher-param',action='append',default=[])
p.add_argument('--exclusive-cpu-confirmed',action='store_true')
a=p.parse_args()
if not a.exclusive_cpu_confirmed or a.offset<0 or not 1<=a.games<=256 or not 1<=a.workers<=16 or not 1<=a.hash<=256:p.error('bounded exclusive CPU trial required')
from itertools import islice
with (a.plan/'jobs.jsonl').open() as f:jobs=[json.loads(l) for l in islice(f,a.offset,a.offset+a.games)]
if not jobs:raise ValueError('empty plan')
def run(mode):
 def task(js):
  inp=''.join(f"{j['id']}\t{' '.join(j['moves'])}\t{' '.join(f'{ply}:{mode}' for ply,m,k in j['selected'])}\n" for j in js)
  cp=subprocess.run([str(a.engine),'label-selected',str(a.net),str(a.hash),*a.teacher_param],input=inp,text=True,capture_output=True,check=True,timeout=600)
  rs=[r.split('\t') for r in cp.stdout.splitlines()]
  expected=[(str(j['id']),str(ply)) for j in js for ply,_,_ in j['selected']]
  if [tuple(r[:2]) for r in rs]!=expected:raise ValueError('row mismatch')
  return rs
 t=time.perf_counter()
 with concurrent.futures.ThreadPoolExecutor(a.workers) as e:
  rows=sum(e.map(task,[jobs[i:i+4] for i in range(0,len(jobs),4)]),[])
 return rows,time.perf_counter()-t
ref,dt=run('d')
for mode in ('n','r','q'):
 rows,seconds=run(mode);cp=[];mc=0;bad=0;retained=0;ref_rejects=0
 for x,y in zip(rows,ref):
  t,v=x[3].split();u,w=y[3].split()
  error=(abs(int(v)-int(w)) if t==u=='cp' else None)
  mate_change=error is None and x[3]!=y[3]
  if error is not None:cp.append(error)
  mc+=mate_change
  if x[-1]!='-':
   retained+=1;bad+=bool(mate_change or (error is not None and error>=150));ref_rejects+=y[-1]=='-'
 print(json.dumps(dict(mode=mode,requests=len(rows),seconds=seconds,accepted=retained,accepted_s=retained/seconds,
   nodes=sum(int(r[6]) for r in rows),mae=statistics.mean(cp),severe_cp=sum(v>=150 for v in cp),
   mate_changes=mc,severe_accepted=bad,reference_rejected_but_accepted=ref_rejects,deep_seconds=dt,release_approved=False)),flush=True)
