#!/usr/bin/env python3
"""queue a match: q.py prio name A B [match.py args]"""
import json,sys
from pathlib import Path
C=Path(__file__).resolve().parent; W=C.parents[3]; pr,n,a,b,*r=sys.argv[1:]
r+=[] if '--conc' in r else ['--conc','14']
kind='nodes' if '--nodes' in r else 'tc'
json.dump(dict(cmd=[str(W/'pytorch-v05-cu132/Scripts/python.exe'),'-u',str(C/'match.py'),n,str(C/f'cfg/{a}.json'),str(C/f'cfg/{b}.json'),*r],kind=kind,workers=int(r[r.index('--conc')+1]),resume=True),open(C/f'queue/cpu/{pr}-{n}.json','w'),indent=1)
