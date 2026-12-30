"""finished attack-input net -> engine file, parity with PyTorch, config: thr_match.py NAME-NUMBER, env THR/THRW as in training  (then match.py is queued separately)"""
import json,os,re,subprocess,sys
from pathlib import Path
C=Path(__file__).resolve().parent; k=sys.argv[1]; os.environ.setdefault('THR','1'); assert any('finished' in x.read_text() for x in (C/'logs').glob(f'0*-thr{k}.log')),'training not finished'
ck=sorted((C/f'train/thr{k}').glob('ema-*.pt'))[-1]; O=C/f'engines/thr{k}.bnn'; E=C/'engines/n13/blackthink.exe'
subprocess.run([sys.executable,str(C/'finalize_thr.py'),str(ck),str(O)],check=True,cwd=C); t=subprocess.run([sys.executable,str(C/'parity_thr.py'),str(E),str(ck),str(O)],check=True,cwd=C,capture_output=True,text=True).stdout; print(t)
m=re.search(r'^(\d+) (True|False).*max ([\d.]+)',t,re.M)
if not m or m[1]!='400' or m[2]!='True' or float(m[3])>2: sys.exit('PARITY FAILED')
O.with_suffix('.parity').write_text(t); (C/f'cfg/thr{k}.json').write_text(json.dumps(dict(exe=E.as_posix(),net=O.as_posix(),opts={})))
