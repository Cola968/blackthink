from pathlib import Path
import concurrent.futures,subprocess,json,time,hashlib
P=Path('.').resolve();B=P.parents[1];net=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn'
assert hashlib.file_digest(net.open('rb'),'sha256').hexdigest()=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
def run(i):
 d=P/f'worker{i}';assert not (d/'RAW.tsv').exists(),'do not overwrite existing raw records';t=time.monotonic()
 with (d/'PROBE.log').open('wb')as log:
  r=subprocess.run([str(P/'probe'),str(net)],cwd=d,stdout=log,stderr=subprocess.STDOUT)
 out=dict(worker=i,exit=r.returncode,wall_s=time.monotonic()-t)
 print(out,flush=True);return out
with concurrent.futures.ThreadPoolExecutor(max_workers=6)as x:results=list(x.map(run,range(6)))
P.joinpath('WORKERS.json').write_text(json.dumps(results,indent=2)+'\n')
assert all(r['exit']==0 for r in results)
