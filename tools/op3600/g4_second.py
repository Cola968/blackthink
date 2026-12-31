"""after the four selection matches: the two arms with most points get 2,000 fresh games each against G3 (unused sealed openings, same new seed for both). Written 31.12. 10:10 when only arm A was known. g4_second.py [--dry]"""
import json,os,re,sys
from pathlib import Path
C=Path(__file__).resolve().parent; R={}
for l in open(C/'results.jsonl'):
    r=json.loads(l)
    if re.fullmatch('g4[ABCD]-g3',r['name']) and 'Games: 800,' in r.get('Games:',''): R[r['name'][2]]=(float(re.search(r'Points: ([\d.]+)',r['Games:'])[1]),r['Elo:'],r['forfeits'],r['disconnects'])
for a,x in sorted(R.items()): print(a,x)
if len(R)!=4: sys.exit('not all four matches are finished')
j=json.load(open(C/'done/0000-g4A-g3.json')); py=j['cmd'][0]; best=sorted(R,key=lambda a:-R[a][0])[:2]; print('second round',best)
for i,a in enumerate(best):
    o=dict(cmd=[py,'-u',(C/'match.py').as_posix(),f'g4{a}-g3-final',(C/f'cfg/thrG4{a}.json').as_posix(),(C/'cfg/g3-n13.json').as_posix(),*'--tc 5+0.05 --conc 12 --games 2000 --seed 8401 --book'.split(),(C/'sealed/openings-g4.epd').as_posix()],kind='tc',workers=12,resume=True,env={}); t=C/f'queue/cpu/0002-g4{a}-final.json'
    if '--dry' in sys.argv: print(o['cmd'][3:]); continue
    t.with_suffix('.tmp').write_text(json.dumps(o,indent=1)); os.replace(t.with_suffix('.tmp'),t)
