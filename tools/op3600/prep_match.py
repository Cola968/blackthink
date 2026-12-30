"""finished attack net K -> export, parity check, config, then the match against G3 in the same job (env as in training). prep_match.py K name [match.py args]"""
import subprocess,sys
from pathlib import Path
C=Path(__file__).resolve().parent; k,n,*r=sys.argv[1:]
subprocess.run([sys.executable,str(C/'thr_match.py'),k],check=True,cwd=C)
sys.exit(subprocess.call([sys.executable,'-u',str(C/'match.py'),n,str(C/f'cfg/thr{k}.json'),str(C/'cfg/g3-n13.json'),*r],cwd=C))
