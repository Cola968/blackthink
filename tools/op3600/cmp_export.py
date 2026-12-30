"""export the three comparison nets, check each against PyTorch (as net_match.py), write their configs; resumable"""
import json,re,subprocess,sys
from pathlib import Path
C=Path(__file__).resolve().parent; E=C/'engines/n7/blackthink.exe'
for n in ('new','mix','old'):
    L=sorted((C/f'train/cmp-{n}').glob('ema-*.pt')); assert L and 'finished' in (C/f'logs/01{dict(new=0,mix=1,old=2)[n]}-{n}.log').read_text(), n+' not finished'
    O=C/f'engines/cmp-{n}.bnn'; ok=O.with_suffix('.parity')
    if not ok.exists():
        subprocess.run([sys.executable,str(C/'finalize_a4.py'),str(L[-1]),str(O)],check=True,cwd=C); t=subprocess.run([sys.executable,str(C/'parity_a4.py'),str(E),str(L[-1]),str(O)],check=True,cwd=C,capture_output=True,text=True).stdout
        m=re.search(r'^(\d+) (True|False).*max ([\d.]+)',t,re.M); print(n,L[-1].name,t,flush=True)
        if not m or m[1]!='400' or m[2]!='True' or float(m[3])>2: sys.exit('PARITY FAILED '+n)
        ok.write_text(t)
    (C/f'cfg/cmp{n}.json').write_text(json.dumps(dict(exe=E.as_posix(),net=O.as_posix(),opts={})))
