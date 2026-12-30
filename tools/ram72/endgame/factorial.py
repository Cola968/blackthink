"""Fresh KBN 2x2 geometry factorial, no training or production changes."""
import argparse,collections,hashlib,json,random,sqlite3,time,os,pathlib
import chess,chess.engine,chess.syzygy,numpy as np
from diagnose import compose,oracle,play,configure
from targeted import gate_read
from produce_night_selfplay import digest_hit,telemetry
from verify_night_selfplay import orbit,sha
here=pathlib.Path(__file__).resolve().parent
r=here.parent.parent/'night';root=r/'handover-g3';cal=r.parent/'calibration'
exe,net,dig=gate_read(root/'quarantine-gate.json')
uho=r.parent/'holdout-uho/uho-digests.u64';assert sha(uho)=='50e9f80512b5dc8a9d81f5ea3a3fd8c31976b485cbaa137f95752b4d38952c9a'
udig=np.memmap(uho,dtype='<u8',mode='r');guide=here.parent/'guide-build/blackthink-guide';factor=here/'factor-build/blackthink-factor'
p=here/'tb';fn=['KBNvK.rtbw','KBNvK.rtbz','KBvK.rtbw','KBvK.rtbz','KNvK.rtbw','KNvK.rtbz'];checks={n:h for h,n in [l.split() for l in (p/'checksums').read_text().splitlines()] if n in fn}
for n in fn:assert sha(p/n)==checks[n]
def tb():return chess.syzygy.open_tablebase(str(here/'tb'),load_wdl=True,load_dtz=True)
def freeze():
 known=set()
 for path in [r/'eval-overlap-final-20261230/eval-only-orbits.hex',cal/'calibration-eval-only.hex',here/'eval-only-orbits.hex',r/'adaptive-eval-pilot-20261230/eval-only-orbits.hex',here/'practical-eval-only-orbits.hex',here/'practical-critical-eval-only.hex']:
  known.update(bytes.fromhex(x.strip()) for x in path.open())
 rows=[];counts=collections.Counter();reject=collections.Counter()
 with sqlite3.connect(f'file:{root}/night-dedup.sqlite?mode=ro',uri=True) as db,tb() as table:
  db.execute('BEGIN');snapshot=db.execute('SELECT count(*) FROM seen').fetchone()[0]
  for i in range(50000):
   if len(rows)==40:break
   seed=202612300300000000+i;bo,a=compose(seed,'BN','');k=orbit(bo)
   if k in known or digest_hit(bo,dig) or digest_hit(bo,udig) or db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone():reject['overlap']+=1;continue
   w,d=oracle(table,bo,a)
   if w!=2:reject['reference_stratum']+=1;continue
   bin_='hard' if d>=40 else 'easier'
   if counts[bin_]>=20:continue
   counts[bin_]+=1;known.add(k);rows.append({'id':f'OP3700-FACTOR-{i:05d}','name':'KBN-K','seed':seed,'fen':bo.fen(),'attacker':a,'wdl_reference':w,'dtz_reference':d,'bin':bin_})
  assert len(rows)==40
  db.commit()
 manifest={'scope':'EVAL_ONLY; no training','owner':'Sentinel_30eb04b21e848191b967ce84fe02272b','starts':rows,'budgets':[20000],'defender_budget':20000,'variant':'2x2 factorial raw corner weight30 or0, king weight12 or0','counts':dict(counts),'rejections':dict(reject),'production_snapshot_rows':snapshot,'table_sha256':checks,'source_sha':sha(__file__),'factor_engine_sha':sha(factor),'guide_engine_sha':sha(guide),'frozen_engine_sha':sha(exe),'net_sha':sha(net),'uho_sha':sha(uho)}
 (here/'factorial-manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
 print('FROZEN',len(rows),manifest['counts'],snapshot,sha(here/'factorial-manifest.json'),flush=True)
def parity():
 s=json.loads((here/'manifest.json').read_text())['starts'][:12];rows=[]
 with chess.engine.SimpleEngine.popen_uci([str(guide)],timeout=30) as a,chess.engine.SimpleEngine.popen_uci([str(factor)],timeout=30) as b:
  configure(a,net);configure(b,net)
  for x in s:
   for flag in (0,1):
    for e in (a,b):e.configure({'DiagKbnGuide':flag,'DiagKbbGuide':0})
    z=[]
    for e in (a,b):
     q=e.play(chess.Board(x['fen']),chess.engine.Limit(nodes=20000),game=f'factor-parity-{x["id"]}-{flag}',info=chess.engine.INFO_ALL);z.append((q.move.uci(),telemetry(q.info,q.move,20000)))
    assert z[0]==z[1],(x['id'],flag,z);rows.append([x['id'],flag])
 (here/'factorial-parity.json').write_text(json.dumps({'status':'PASS','n':len(rows),'guide_sha':sha(guide),'factor_sha':sha(factor),'rows':rows},indent=2)+'\n');print('PARITY',len(rows),flush=True)
def run(lane):
 mf=json.loads((here/'factorial-manifest.json').read_text());starts=mf['starts'];out=here/f'factorial-lane{lane}.jsonl';done=set()
 if out.exists():
  for line in out.open():
   g=json.loads(line);done.add((g['start_id'],g['variant']))
 variants=[('BASE',0,0),('CORNER',30,0),('KING',0,12),('BOTH',30,12)]
 with out.open('a') as f,tb() as table,chess.engine.SimpleEngine.popen_uci([str(factor)],timeout=30) as attack,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as defend:
  configure(attack,net);configure(defend,net);n=len(done)
  for i,s in enumerate(starts):
   if i%2!=lane:continue
   for j in range(4):
    v,c,k=variants[(i+j)%4]
    if (s['id'],v) in done:continue
    attack.configure({'DiagKbnGuide':int(v!='BASE'),'DiagKbbGuide':0,'DiagCornerWeight':c,'DiagKingWeight':k})
    g=play(attack,defend,s,20000,v,table,time.monotonic()+120);assert g['termination']!='deadline'
    f.write(json.dumps(g,separators=(',',':'))+'\n');f.flush();os.fsync(f.fileno());n+=1
    if n%12==0:print('lane',lane,'complete',n,flush=True)
 assert n==80
 print('LANE_COMPLETE',lane,n,sha(out),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['freeze','parity','run']);p.add_argument('--lane',type=int);a=p.parse_args()
 if a.mode=='freeze':freeze()
 elif a.mode=='parity':parity()
 else:run(a.lane)
