"""Fresh EVAL_ONLY KBN confirmation, fixed 200+40 starts, paired 10k/20k.
Syzygy reference never consumed by engine; previous outputs excluded, no training.
"""
import argparse,collections,hashlib,json,random,sqlite3,time,os,pathlib
import chess,chess.engine,chess.syzygy,numpy as np
from diagnose import compose,oracle,play,configure
from targeted import gate_read
from produce_night_selfplay import digest_hit
from verify_night_selfplay import orbit,sha,require
here=pathlib.Path(__file__).resolve().parent
r=here.parent.parent/'night';root=r/'handover-g3';cal=r.parent/'calibration'
exe,net,dig=gate_read(root/'quarantine-gate.json')
guide=here.parent/'guide-build/blackthink-guide'
assert sha(guide)=='fd1829b9a90d39c4d98f0bc4ea2ad28677982ea81f5658f28516ec247b873f52'
tbpath=here/'tb'
tbnames=[m+'.'+e for m in ['KBNvK','KBvK','KNvK','KBBvK'] for e in ['rtbw','rtbz']]
check={name:digest for digest,name in [x.split() for x in (tbpath/'checksums').read_text().splitlines()] if name in tbnames}
for n in tbnames: assert sha(tbpath/n)==check[n]
def tb():return chess.syzygy.open_tablebase(str(tbpath),load_wdl=True,load_dtz=True)
def freeze():
 known=set()
 for path in [r/'eval-overlap-final-20261230/eval-only-orbits.hex',cal/'calibration-eval-only.hex']:
  known.update(bytes.fromhex(x.strip()) for x in path.open())
 rows=[];counts=collections.Counter();reject=collections.Counter()
 with sqlite3.connect(f'file:{root}/night-dedup.sqlite?mode=ro',uri=True) as db,tb() as table:
  db.execute('BEGIN')
  snapshot=db.execute('SELECT count(*) FROM seen').fetchone()[0]
  for mat,target in [('BN',200),('BB',40)]:
   for i in range(50000):
    if sum(v for (m,_),v in counts.items() if m==mat)>=target:break
    seed=202612300100000000+int(mat=='BB')*100000+i
    b,a=compose(seed,mat,'');k=orbit(b)
    if k in known or digest_hit(b,dig) or db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone():reject['overlap']+=1;continue
    w,d=oracle(table,b,a)
    if w!=2 or d is None:reject['reference_non_win']+=1;continue
    # Stratify KBN by reference DTZ (not mate distance); two bins, balanced.
    bin_='hard' if d>=(40 if mat=='BN' else 25) else 'easier'
    if counts[(mat,bin_)]>=target//2:reject['stratum_full']+=1;continue
    counts[(mat,bin_)]+=1;known.add(k)
    rows.append({'id':f'OP3700-200-{mat}-{i:05d}','name':'KBN-K' if mat=='BN' else 'KBB-K','seed':seed,'fen':b.fen(),'attacker':a,'wdl_reference':w,'dtz_reference':d,'bin':bin_})
  assert len(rows)==240
  db.commit()
 manifest={'scope':'EVAL_ONLY; no training','owner':'Sentinel_30eb04b21e848191b967ce84fe02272b','starts':rows,'budgets':[10000,20000],'defender_budget':20000,'variant':'material-specific guide only (KBN or KBB), other option off','counts':{f'{k[0]}:{k[1]}':v for k,v in counts.items()},'rejections':dict(reject),'production_snapshot_rows':snapshot,'table_sha256':check,'source_sha':sha(__file__),'guide_sha':sha(guide),'frozen_engine_sha':sha(exe),'net_sha':sha(net)}
 (here/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
 print('FROZEN',len(rows),manifest['counts'],snapshot,sha(here/'manifest.json'),flush=True)
def run(lane):
 mf=json.loads((here/'manifest.json').read_text());starts=mf['starts'];out=here/f'lane{lane}.jsonl'
 completed=set()
 if out.exists():
  for line in out.open():
   g=json.loads(line);completed.add((g['start_id'],g['budget'],g['variant']))
 with out.open('a') as f,tb() as table,chess.engine.SimpleEngine.popen_uci([str(guide)],timeout=30) as attack,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as defend:
  configure(attack,net);configure(defend,net);done=len(completed)
  for i,s in enumerate(starts):
   if i%2!=lane:continue
   combos=[('BASE',10000),('GUIDE',10000),('BASE',20000),('GUIDE',20000)]
   for j in range(4):
    v,n=combos[(i+j)%4]
    if (s['id'],n,v) in completed:continue
    attack.configure({'DiagKbnGuide':int(v=='GUIDE' and s['name']=='KBN-K'),'DiagKbbGuide':int(v=='GUIDE' and s['name']=='KBB-K')})
    g=play(attack,defend,s,n,v,table,time.monotonic()+120)
    assert g['termination']!='deadline'
    f.write(json.dumps(g,separators=(',',':'))+'\n');f.flush();os.fsync(f.fileno());done+=1
    if done%20==0:print('lane',lane,'complete',done,flush=True)
 assert done==480
 print('LANE_COMPLETE',lane,done,sha(out),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['freeze','run']);p.add_argument('--lane',type=int);a=p.parse_args()
 if a.mode=='freeze':freeze()
 else:run(a.lane)
