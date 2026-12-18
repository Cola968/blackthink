import json,re,sys
from pathlib import Path
R=Path(sys.argv[1]);out=[]
def last(p):
    t=Path(p).read_text(errors='ignore').splitlines()
    l=[x for x in t if x.startswith(('final','decision-point'))];v=[x for x in t if x.startswith('verdict:')]
    if not l:return None
    m=re.search(r'pairs\s+(\d+).*?Elo ([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]\s+LLR ([+-][\d.]+).*?forfeits c/b (\S+)',l[-1])
    return (m.groups() if m else ('?',)*6)+((v[-1][9:].split('wall')[0].strip() if v else '?'),)
def row(n,p):
    g=last(p);return f'| {n} | '+(' | '.join(g) if g else 'n/a')+' |'
H='| test | pairs | Elo | CI low | CI high | LLR | forfeits c/b | verdict |\n|---|---|---|---|---|---|---|---|'
out.append('## Gen9 control chain (vs A8F unless noted; fixed-node SPRT [0,15] for RL*, W2, Y, X as run by n6_gen9_control.py)\n'+H)
for n,f in [('RL100','rl100-vs-a8f'),('RL25','rl25-vs-a8f'),('RL100 vs RL25','rl100-vs-rl25'),('W2 warm start','w2-vs-a8f'),('Y long train, gen9 pool','y-vs-a8f'),('X pool gen9+gen8','x-vs-a8f')]:out.append(row(n,R/'ctl9'/(f+'.log')))
out.append('\n## Training metrics (val_loss is NOT comparable across different pools/labels)\n| run | epochs | first val | last val | best val (epoch) | last-line time |\n|---|---|---|---|---|---|')
for v in ['rl100','rl25','w2','y','x']:
    t=(R/'ctl9'/f'train-h512-ctl-{v}.log').read_text(errors='ignore').splitlines()
    e=[(int(m.group(1)),float(m.group(2))) for x in t for m in [re.search(r'epoch (\d+)/\d+: val_loss ([\d.]+)',x)] if m]
    tm=re.search(r'\((?:step \d+, )?([\d]+) s\)',t[-3] if len(t)>2 else '') 
    if e:b=min(e,key=lambda z:z[1]);out.append(f'| {v} | {len(e)} | {e[0][1]} | {e[-1][1]} | {b[1]} (ep {b[0]}) | {t[-3][-40:] if len(t)>2 else ""} |')
out.append('\n## Search candidates (A8F net both sides, candidate = option ON vs same exe default; fixed-seed paired openings; [0,15])\n'+H)
for l in (R/'queue/results.jsonl').read_text().splitlines():
    d=json.loads(l);out.append(row(f"{d['name']} ({' '.join(d['opts'])}, {d['tc']})",R/'queue'/(d['name']+'.log')))
print('\n'.join(out))
