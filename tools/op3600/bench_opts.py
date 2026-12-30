import re,subprocess,sys
from pathlib import Path
C=Path(__file__).resolve().parent
for o in sys.argv[2:]:
    e,*x=o.split(); i=f"setoption name EvalFile value {(C/'engines'/sys.argv[1]).as_posix()}\n"+''.join(f"setoption name {k.split('=')[0]} value {k.split('=')[1]}\n" for k in x)+'bench 13\nquit\n'
    p=subprocess.run([str(C/f'engines/{e}/blackthink.exe')],input=i,capture_output=True,text=True); t=p.stdout+p.stderr; assert 'loaded' in t,t[-400:]
    print(f'{o:32}',' | '.join(re.findall(r'(?:searched: \d+|NPS: \d+|nodes depth.*)',t)))
