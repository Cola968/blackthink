"""day job: merge night data (first, better labels win) with pack-all, then train; resumable. merge_train.py PACK_NAME TRAIN_NAME [train_a4 args]"""
import subprocess,sys,time
from pathlib import Path
C=Path(__file__).resolve().parent; pk,tr,*r=sys.argv[1:]; P=C/pk
if not (P/'manifest.json').exists():
    if P.exists(): P.rename(C/f'{pk}-partial-{int(time.time())}')
    subprocess.run([sys.executable,'-u',str(C/'merge_data.py'),str(P),str(C/'data/*.btd'),str(C/'pack-all/*.btd')],check=True)
sys.exit(subprocess.run([sys.executable,'-u',str(C/'train_a4.py'),'--pack',str(P),'--out',str(C/'train'/tr),*r]).returncode)
