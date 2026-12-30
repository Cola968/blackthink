"""finished plain net -> export, parity, config, match against G3. prep_plain.py NAME ckpt matchname [match.py args]"""
import json,re,subprocess,sys
from pathlib import Path
C=Path(__file__).resolve().parent; k,ck,n,*r=sys.argv[1:]; O=C/f'engines/{k}.bnn'; E=C/'engines/n13/blackthink.exe'; assert any('finished' in x.read_text() for x in (C/'logs').glob(f'0*-{k}.log')),'training not finished'
subprocess.run([sys.executable,str(C/'finalize_a4.py'),str(C/ck),str(O)],check=True,cwd=C)
t=subprocess.run([sys.executable,str(C/'parity_a4.py'),str(E),str(C/ck),str(O)],check=True,cwd=C,capture_output=True,text=True).stdout; print(t,flush=True); m=re.search(r'^(\d+) (True|False).*max ([\d.]+)',t,re.M)
if not m or m[1]!='400' or m[2]!='True' or float(m[3])>2: sys.exit('PARITY FAILED')
O.with_suffix('.parity').write_text(t); (C/f'cfg/{k}.json').write_text(json.dumps(dict(exe=E.as_posix(),net=O.as_posix(),opts={})))
sys.exit(subprocess.call([sys.executable,'-u',str(C/'match.py'),n,str(C/f'cfg/{k}.json'),str(C/'cfg/g3-n13.json'),*r],cwd=C))
