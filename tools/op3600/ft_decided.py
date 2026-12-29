"""day job: warm start from the best net on night data, one old file pair and the decided positions; needs 047-decided"""
import subprocess,sys,time
from pathlib import Path
C=Path(__file__).resolve().parent; P=C/'pack-ft-decided'; 
for _ in range(720):   # the GPU lane may be ahead of the CPU lane
    if not any((C/d/'047-decided.json').exists() for d in ('jobs','queue/cpu')): break
    time.sleep(10)
D=sorted((C/'data-decided').glob('train-d*.btd'))
if not D or sum(f.stat().st_size for f in D)<32*2_000_000: sys.exit('decided positions are missing')
if not (P/'manifest.json').exists():
    if P.exists(): P.rename(C/f'pack-ft-decided-partial-{int(time.time())}')
    subprocess.run([sys.executable,'-u',str(C/'merge_data.py'),str(P),str(C/'data-decided/*.btd'),str(C/'data/*.btd'),str(C/'pack-all/t10.btd'),str(C/'pack-all/t11.btd'),str(C/'pack-all/v16.btd')],check=True)
sys.exit(subprocess.run([sys.executable,'-u',str(C/'train_a4.py'),'--pack',str(P),'--out',str(C/'train/ft-decided'),'--hidden','768','--epochs','3','--lr','0.00015','--reg','0.0004','--init',str(C/'train/a4s8/ema-07.pt')]).returncode)
