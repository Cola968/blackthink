"""measured generator throughput with G3 as teacher: gen_rate.py   (10k and 20k nodes, 14 and 5 threads, the same exclusion list as tonight; output is disposable)"""
import json,os,re,subprocess,time
from pathlib import Path
C=Path(__file__).resolve().parent; D=C/'gentest-rate'; D.mkdir(exist_ok=True); R=[]; e=dict(os.environ); [e.pop(k,None) for k in ('GEN_SOFT','GEN_WPCT','GEN_STARTS')]
for n,t,m in ((10000,14,.06),(20000,14,.03),(10000,5,.025),(20000,5,.0125)):
    t0=time.time(); o=subprocess.run([str(C/'night/bt_gen9.exe'),str(C/'final/candidate-g3-e04/g3-e04.bnn'),str(C/'exclude-g4.hex'),str(D),str(n),str(t),str(m)],capture_output=True,text=True,env=e,creationflags=0x08000000).stdout; s=time.time()-t0
    p=int(re.search(r'finished: (\d+)',o)[1]); q=int(re.search(r'changing: \d+ of (\d+)',o)[1]); r=dict(nodes=n,threads=t,seconds=round(s,1),rows=p,searched=q,rows_per_hour=round(p/s*3600),kept=round(p/q,3)); R.append(r); print(json.dumps(r),flush=True)
(C/'gen_rate.json').write_text(json.dumps(R,indent=1))
