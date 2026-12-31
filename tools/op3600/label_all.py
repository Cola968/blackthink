"""gross label errors of every kind of new rows, one process per kind: night r s w t (4,000 rows each), Ram M middlegames, E endgames, H H40 (2,000 each); reference 40,000 nodes, large differences 320,000. Files are only linked. Result: label-check/result.txt"""
import glob,os,subprocess,sys
from pathlib import Path
C=Path(__file__).resolve().parent; D=C/'label-check'; D.mkdir(exist_ok=True); S=C/('g4-src' if (C/'g4-src').exists() else 'g4-src-test')
for k in 'rswt':
    for f in glob.glob(str(C/f'data4/train-{k}-n24000-*.btd')):
        if not (D/Path(f).name).exists(): os.link(f,D/Path(f).name)
for k,g in (('M','ram-mid-*-train'),('E','ram-end-*-train'),('H','ram-h40-train')):
    for f in glob.glob(str(S/(g+'.btd'))):
        if not (D/f'train-{k}-{Path(f).name}').exists(): os.link(f,D/f'train-{k}-{Path(f).name}')
P=[(k,subprocess.Popen([sys.executable,str(C/'label_tail.py'),str(D),k,'4000' if k in 'rswt' else '2000','40000'],stdout=subprocess.PIPE,text=True)) for k in 'rswtMEH']; bad=0; O=[]
for k,p in P: O.append(p.communicate()[0].strip()); bad|=p.returncode
t='\n'.join(O); (D/'result.txt').write_text(t+'\n'); print(t); sys.exit(bad)
