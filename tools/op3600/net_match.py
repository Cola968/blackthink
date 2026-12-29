"""export an EMA checkpoint, check it against PyTorch, then play it: net_match.py ckpt out.bnn cfgname opponent match_name [match.py args]; resumable"""
import json,re,subprocess,sys,time
from pathlib import Path
C=Path(__file__).resolve().parent; ck,out,cfg,opp,name,*r=sys.argv[1:]; O=C/out; E=C/'engines/n7/blackthink.exe'; ok=O.with_suffix('.parity')
for _ in range(180):   # the training may still be running (max 15 min)
    if (C/ck).exists(): break
    time.sleep(5)
if not ok.exists():
    time.sleep(3)
    subprocess.run([sys.executable,str(C/'finalize_a4.py'),str(C/ck),str(O)],check=True,cwd=C)
    t=subprocess.run([sys.executable,str(C/'parity_a4.py'),str(E),str(C/ck),str(O)],check=True,cwd=C,capture_output=True,text=True).stdout; print(t,flush=True)
    m=re.search(r'^(\d+) (True|False).*max ([\d.]+)',t,re.M)
    if not m or m[1]!='400' or m[2]!='True' or float(m[3])>2: sys.exit('PARITY FAILED, no match')
    ok.write_text(t)
(C/f'cfg/{cfg}.json').write_text(json.dumps(dict(exe=E.as_posix(),net=O.as_posix(),opts={})))
sys.exit(subprocess.run([sys.executable,'-u',str(C/'match.py'),name,str(C/f'cfg/{cfg}.json'),str(C/f'cfg/{opp}.json'),*r]).returncode)
