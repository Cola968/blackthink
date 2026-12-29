"""day job: warm start. ft.py NAME INIT EPOCHS LR WAITFOR SOURCE... ; WAITFOR = '-' or name of a cpu job that must have ended first; sources best label first"""
import subprocess,sys,time
from pathlib import Path
C=Path(__file__).resolve().parent; name,init,ep,lr,w,*src=sys.argv[1:]; P=C/f'pack-{name}'
for _ in range(2000):
    if w=='-' or not any((C/d/f'{w}.json').exists() for d in ('jobs','queue/cpu')): break
    time.sleep(10)
if not (P/'manifest.json').exists():
    if P.exists(): P.rename(C/f'pack-{name}-partial-{int(time.time())}')
    subprocess.run([sys.executable,'-u',str(C/'merge_data.py'),str(P),*[str(C/s) for s in src]],check=True)
sys.exit(subprocess.run([sys.executable,'-u',str(C/'train_a4.py'),'--pack',str(P),'--out',str(C/f'train/{name}'),'--hidden','768','--epochs',ep,'--lr',lr,'--reg','0.0004','--init',str(C/init)]).returncode)
