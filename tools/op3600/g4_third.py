"""after the second round, rules fixed 31.12. 12:15 while D was still playing (A 1,083.5 of 2,000; D 647 of 1,196):
winner = more points of 2,000 in the second round; if A and D are less than 20 points apart (about 3.5 Elo, far inside the noise) the mean of both rounds decides, then A (simpler data).
g4_third.py long : winner - G3, 800 games 20+0.2, sealed/openings-g4.epd, new seed
g4_third.py ext  : winner and G3 against the six foreign engines, 10+0.1, 200 new openings, 2,400 games per side, no adjudication; only if the long match is above 0
Both are resumable and choose the same net again after a pause."""
import json,re,subprocess,sys
from pathlib import Path
C=Path(__file__).resolve().parent; R={json.loads(l)['name']:json.loads(l) for l in open(C/'results.jsonl')}
def pts(n,g):
    x=R.get(n,{}).get('Games:',''); m=re.search(r'Games: (\d+),.*Points: ([\d.]+)',x)
    if not m or int(m[1])!=g: sys.exit(f'{n} is not finished')
    return float(m[2])
p={a:pts(f'g4{a}-g3-final',2000) for a in 'AD'}; q={a:p[a]+pts(f'g4{a}-g3',800) for a in 'AD'}
w=max('AD',key=p.get) if abs(p['A']-p['D'])>=20 else ('D' if q['D']>q['A'] else 'A'); print('second round',p,'both rounds',q,'winner',w,flush=True)
A=str(C/f'cfg/thrG4{w}.json'); B=str(C/'cfg/g3-n13.json'); long=f'g4{w}-g3-20s'
if sys.argv[1]=='long': c=['match.py',long,A,B,*'--tc 20+0.2 --conc 12 --games 800 --seed 8402 --book'.split(),str(C/'sealed/openings-g4.epd')]
else:
    if pts(long,800)<=400: sys.exit('long match not above 0: no external match')
    c=['ext_match.py',f'ext-g4{w}-g3',A,B,*'--tc 10+0.1 --rounds 200 --conc 6 --seed 9602'.split()]
if '--dry' in sys.argv: print(c); sys.exit()
sys.exit(subprocess.run([sys.executable,'-u',str(C/c[0]),*c[1:]]).returncode)
