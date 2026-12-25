"""E064 actual same-function A3 width cost only. Execute *after* E062 screen and all other local processes finish."""
from pathlib import Path
import hashlib,json,subprocess,os,statistics,random,math,time
P=Path(__file__).resolve().parent
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
r=json.load((P/'RESULT.json').open());audit=json.load((P/'WIDTH-INTEGER-FUNCTION-AUDIT.json').open());assert all(q['exact_integer_function_identity']for q in audit['comparisons']if q['seed']==83)
assert (P/'RESEARCH-ONLY-E062-SCREEN/SUMMARY.json').exists()
net={}
for x in r['results']:
 if x['seed']==83:
  f=P/'RESEARCH-ONLY-E062-runs'/x['bnn'];assert sha(f)==x['bnn_sha256'];net[x['width']]=f
assert set(net)=={512,768,1024}
exe=P/'width_speed';assert exe.exists()
fens=(P/'NEW-DEVVAL-Q3-FENS.txt').read_text().splitlines();core=min(os.sched_getaffinity(0));out=P/'WIDTH-SPEED';out.mkdir(exist_ok=False)
# Before any candidate timing, reference-only 1M budget preflight in frozen fresh devval order, take first six that are exact.
def run(H,fen):
 cmd=['taskset','-c',str(core),str(exe),str(net[H]),'1000000','0','0',fen]
 q=subprocess.run(cmd,capture_output=True,text=True,timeout=60,check=True)
 z=next(x for x in q.stdout.splitlines()if x.startswith('RESULT\t')).split('\t');assert int(z[7])==0
 return dict(width=H,nodes=int(z[1]),cpu_ns=int(z[5]),wall_ns=int(z[6]),parity=z[1:5]+z[7:],raw=q.stdout.strip())
sel=[];pre=[]
for i,fen in enumerate(fens):
 x=run(512,fen);pre.append(dict(index=i,nodes=x['nodes'],parity=x['parity']))
 if x['nodes']==1000000:sel.append((i,fen))
 if len(sel)==6:break
assert len(sel)==6
plan=dict(scope='Actual exclusive A3 width cost only; identical quantized function seed83; no playing strength claim',driver=sha(exe),cores_pinned=[core],fens=[i for i,f in sel],fens_file=sha(P/'NEW-DEVVAL-Q3-FENS.txt'),preflight=pre,orders=['ABC CBA AA','CBA ABC AA'],actual_nodes_per_search=1000000,net_sha={str(k):sha(v)for k,v in net.items()})
(out/'PLAN.json').write_text(json.dumps(plan,indent=2)+'\n')
rows=[];results=[]
for j,(i,fen) in enumerate(sel):
 order=[512,768,1024,1024,768,512,512,512]if j%2==0 else[1024,768,512,512,768,1024,512,512]
 a=[run(H,fen)for H in order];assert all(x['parity']==a[0]['parity'] and x['nodes']==1000000 for x in a)
 for k,x in enumerate(a):rows.append(dict(fen_index=i,order=k,**x))
 z=dict(fen_index=i,parity=True)
 for m in ['cpu_ns','wall_ns']:
  base=statistics.mean(x[m]for x in a[:6]if x['width']==512)
  for H in (768,1024):z[f'{H}_{m}_nps_percent']=(base/statistics.mean(x[m]for x in a[:6]if x['width']==H)-1)*100
  z[f'AA_{m}_percent']=(a[7][m]/a[6][m]-1)*100
 results.append(z);print(z,flush=True)
(out/'RAW.jsonl').write_text(''.join(json.dumps(q)+'\n'for q in rows))
summary=dict(scope=plan['scope'],actual_nodes=sum(x['nodes']for x in rows),actual_searches=len(rows),full_parity=len(results),results=results,median={k:statistics.median(r[k]for r in results)for k in results[0]if k.endswith('_percent')},raw_sha256=sha(out/'RAW.jsonl'),production_candidate=False)
(out/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary,flush=True)
