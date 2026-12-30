"""Fresh EVAL_ONLY practical material cohort, 20k fixed opponent.
Draw strata test weaker side holding, no external labels.
"""
import argparse,collections,hashlib,json,random,sqlite3,time,os,pathlib
import chess,chess.engine,chess.syzygy,numpy as np
from diagnose import compose,oracle,play,configure
from targeted import gate_read
from produce_night_selfplay import digest_hit
from verify_night_selfplay import orbit,sha
here=pathlib.Path(__file__).resolve().parent
r=here.parent.parent/'night';root=r/'handover-g3';cal=r.parent/'calibration'
exe,net,dig=gate_read(root/'quarantine-gate.json')
uho=r.parent/'holdout-uho/uho-digests.u64';assert sha(uho)=='50e9f80512b5dc8a9d81f5ea3a3fd8c31976b485cbaa137f95752b4d38952c9a'
udig=np.memmap(uho,dtype='<u8',mode='r')
p=here/'tb';fn=(p/'practical-filelist.txt').read_text().splitlines();checks={n:h for h,n in [l.split() for l in (p/'checksums').read_text().splitlines()] if n in fn}
for n in fn:assert sha(p/n)==checks[n]
def tb():return chess.syzygy.open_tablebase(str(here/'tb'),load_wdl=True,load_dtz=True)
def freeze():
 known=set()
 for path in [r/'eval-overlap-final-20261230/eval-only-orbits.hex',cal/'calibration-eval-only.hex',here/'eval-only-orbits.hex',r/'adaptive-eval-pilot-20261230/eval-only-orbits.hex']:
  known.update(bytes.fromhex(x.strip()) for x in path.open())
 rows=[];counts=collections.Counter();reject=collections.Counter()
 classes=[('KRP-KR','RP','R',12,12,12),('KPK','P','',6,6,6),('KPP-K','PP','',6,6,6),('KR-KP','R','P',6,6,10),('KBP-KB-OPPOSITE','BP','B',6,6,1)]
 with sqlite3.connect(f'file:{root}/night-dedup.sqlite?mode=ro',uri=True) as db,tb() as table:
  db.execute('BEGIN');snapshot=db.execute('SELECT count(*) FROM seen').fetchone()[0]
  for ci,(mat,w,b,nwin,ndraw,mindtz) in enumerate(classes):
   for i in range(50000):
    if counts[(mat,2)]>=nwin and counts[(mat,0)]>=ndraw:break
    seed=202612300200000000+ci*100000+i;bo,a=compose(seed,w,b);k=orbit(bo)
    if mat.endswith('OPPOSITE'):
     bs=list(bo.pieces(chess.BISHOP,True))+list(bo.pieces(chess.BISHOP,False))
     if len({bool(chess.BB_SQUARES[s]&chess.BB_LIGHT_SQUARES) for s in bs})!=2:continue
    if k in known or digest_hit(bo,dig) or digest_hit(bo,udig) or db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone():reject['overlap']+=1;continue
    wdl,d=oracle(table,bo,a)
    if wdl==2 and d>=mindtz and counts[(mat,2)]<nwin:side=a
    elif wdl==0 and counts[(mat,0)]<ndraw:side=not a
    else:reject['reference_stratum']+=1;continue
    counts[(mat,wdl)]+=1;known.add(k);rows.append({'id':f'OP3700-PRACTICAL-{ci}-{i:05d}','name':mat,'seed':seed,'fen':bo.fen(),'attacker':side,'wdl_reference':wdl,'dtz_reference':d if wdl==2 else 0,'role':'WIN_CONVERSION' if wdl==2 else 'WEAK_SIDE_DRAW_HOLD'})
   assert counts[(mat,2)]==nwin and counts[(mat,0)]==ndraw,(mat,counts)
  db.commit()
 manifest={'scope':'EVAL_ONLY; no training','owner':'Sentinel_30eb04b21e848191b967ce84fe02272b','starts':rows,'budgets':[10000,20000,40000],'defender_budget':20000,'variant':'BASE only','counts':{f'{k[0]}:{k[1]}':v for k,v in counts.items()},'rejections':dict(reject),'production_snapshot_rows':snapshot,'table_sha256':checks,'source_sha':sha(__file__),'frozen_engine_sha':sha(exe),'net_sha':sha(net),'uho_sha':sha(uho)}
 (here/'practical-manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
 print('FROZEN',len(rows),manifest['counts'],snapshot,sha(here/'practical-manifest.json'),flush=True)
def run(lane):
 mf=json.loads((here/'practical-manifest.json').read_text());starts=mf['starts'];out=here/f'practical-lane{lane}.jsonl';done=set()
 if out.exists():
  for line in out.open():
   g=json.loads(line);done.add((g['start_id'],g['budget']))
 with out.open('a') as f,tb() as table,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as attack,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as defend:
  configure(attack,net);configure(defend,net);n=len(done)
  for i,s in enumerate(starts):
   if i%2!=lane:continue
   for j in range(3):
    budget=(10000,20000,40000)[(i+j)%3]
    if (s['id'],budget) in done:continue
    g=play(attack,defend,s,budget,'BASE',table,time.monotonic()+120);assert g['termination']!='deadline'
    f.write(json.dumps(g,separators=(',',':'))+'\n');f.flush();os.fsync(f.fileno());n+=1
    if n%12==0:print('lane',lane,'complete',n,flush=True)
 assert n==len(starts)*3//2
 print('LANE_COMPLETE',lane,n,sha(out),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['freeze','run']);p.add_argument('--lane',type=int);a=p.parse_args()
 if a.mode=='freeze':freeze()
 else:run(a.lane)
