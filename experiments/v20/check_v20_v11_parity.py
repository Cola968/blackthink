"""Fresh-game UCI parity at identical fixed node budgets, excluding timing."""
import os,re,sys,hashlib
from pathlib import Path
from match_v17_fixed import Engine,paths,options
root=Path(__file__).resolve().parent
def run(e,fen):
    e.send('ucinewgame');e.send('isready');e.wait('readyok')
    e.send('position fen '+fen);e.send('go nodes 8000')
    info=[]
    while True:
        line=e.read()
        if line.startswith('bestmove'):return info,line
        if line.startswith('info depth '):
            info.append(re.sub(r' (?:nps|hashfull|time) \d+','',line))
for tag,exe in [('V20-parity-base','v11v20base/blackthink'),('V20-parity-fast','v11fast20/blackthink')]:
    paths[tag]=exe;options[tag]={}
assert hashlib.sha256(Path(os.environ['BT_NET']).read_bytes()).hexdigest()==os.environ['BT_NET_SHA256']
fens=(root/'openings_v17.fen').read_text().splitlines()[1100:1164]
a,b=Engine('V20-parity-base'),Engine('V20-parity-fast')
try:
    for fen in fens:
        assert run(a,fen)==run(b,fen),fen
finally:
    a.close();b.close()
print(f'{len(fens)} independent positions, exact depth/score/node/PV/bestmove parity (time excluded)')
