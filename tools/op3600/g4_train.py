"""trains arm X of G4 and then hands its match against G3 to the supervisor: g4_train.py X   (runs only after the documented release: pack-g4/RELEASED.txt)"""
import os,shutil,subprocess,sys
from pathlib import Path
C=Path(__file__).resolve().parent; a=sys.argv[1]
if not ((C/'pack-g4/gate.json').exists() and (C/'pack-g4/RELEASED.txt').exists()): sys.exit('NOT RELEASED')
r=subprocess.run([sys.executable,'-u',str(C/'train_thr.py'),'--pack',str(C/f'pack-g4-{a}'),'--val',str(C/'pack-g4'),'--out',str(C/f'train/thrG4{a}'),'--steps','9700','--lr','0.0002','--reg','0.0004','--init',str(C/'train/thr11/ema-02.pt')],cwd=C).returncode
if r: sys.exit(r)
print('finished',flush=True); n=f'0000-g4{a}-g3.json'; t=C/'queue/cpu'/(n+'.tmp'); shutil.copy(C/'prepared/cpu'/n,t); os.replace(t,C/'queue/cpu'/n)
