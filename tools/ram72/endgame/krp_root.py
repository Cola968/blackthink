"""One default-off search hypothesis: exact KRP/KR root alpha-rise depth preservation."""
import argparse,collections,hashlib,json,random,sqlite3,time,os,pathlib
import chess,chess.engine,chess.syzygy,numpy as np
from diagnose import compose,oracle,play,configure
from targeted import gate_read
from produce_night_selfplay import digest_hit,telemetry
from verify_night_selfplay import orbit,sha
here=pathlib.Path(__file__).resolve().parent
r=here.parent.parent/'night';root=r/'handover-g3';cal=r.parent/'calibration';ram=r.parent
exe,net,dig=gate_read(root/'quarantine-gate.json')
uho=ram/'holdout-uho/uho-digests.u64';assert sha(uho)=='50e9f80512b5dc8a9d81f5ea3a3fd8c31976b485cbaa137f95752b4d38952c9a';udig=np.memmap(uho,dtype='<u8',mode='r')
variant=here/'krp-root-build/blackthink-krp-root';p=here/'tb';fn=(p/'practical-filelist.txt').read_text().splitlines();checks={n:h for h,n in [l.split() for l in (p/'checksums').read_text().splitlines()] if n in fn}
for n in fn:assert sha(p/n)==checks[n]
def tb():return chess.syzygy.open_tablebase(str(here/'tb'),load_wdl=True,load_dtz=True)
def freeze():
 known=set();sources={}
 for path in [r/'eval-overlap-final-20261230/eval-only-orbits.hex',cal/'calibration-eval-only.hex',here/'eval-only-orbits.hex',r/'adaptive-eval-pilot-20261230/eval-only-orbits.hex',here/'practical-eval-only-orbits.hex',here/'practical-critical-eval-only.hex',here/'factorial-eval-only-orbits.hex',r/'direct-budget-eval-20261230/frozen/eval-only-orbits.hex',ram/'kz-g3/cost-bench/eval-only-prefixes.hex',ram/'kz-g3/cost-bench/eval-only-starts.hex',ram/'nnue/p0-tech-eval-only.hex']:
  known.update(bytes.fromhex(x.strip()) for x in path.open());sources[str(path.relative_to(ram))]=sha(path)
 rows=[];counts=collections.Counter();reject=collections.Counter()
 with sqlite3.connect(f'file:{root}/night-dedup.sqlite?mode=ro',uri=True) as db,tb() as table:
  db.execute('BEGIN');snapshot=db.execute('SELECT count(*) FROM seen').fetchone()[0]
  for i in range(50000):
   if len(rows)==24:break
   seed=202612300400000000+i;bo,a=compose(seed,'RP','R');k=orbit(bo)
   if k in known or digest_hit(bo,dig) or digest_hit(bo,udig) or db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone():reject['overlap']+=1;continue
   w,d=oracle(table,bo,a)
   if w==2 and d>=12 and counts[2]<16:side=a
   elif w==0 and counts[0]<8:side=not a
   else:reject['reference_stratum']+=1;continue
   counts[w]+=1;known.add(k);rows.append({'id':f'OP3700-KRP-ROOT-{i:05d}','name':'KRP-KR','seed':seed,'fen':bo.fen(),'attacker':side,'wdl_reference':w,'dtz_reference':d if w==2 else 0,'role':'WIN_CONVERSION' if w==2 else 'WEAK_SIDE_DRAW_HOLD'})
  assert len(rows)==24 and counts[2]==16 and counts[0]==8;db.commit()
 manifest={'scope':'EVAL_ONLY; no training','owner':'Sentinel_30eb04b21e848191b967ce84fe02272b','starts':rows,'budget':20000,'defender_budget':20000,'variant':'exact KRP/KR root no post-alpha depth decrement, default OFF','counts':dict(counts),'rejections':dict(reject),'production_snapshot_rows':snapshot,'table_sha256':checks,'source_sha':sha(__file__),'variant_engine_sha':sha(variant),'frozen_engine_sha':sha(exe),'net_sha':sha(net),'uho_sha':sha(uho),'known_eval_source_sha256':sources,'gate':'Win conversions higher with no lost draw holds; exploratory small sample only'}
 (here/'krp-root-manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n');print('FROZEN',len(rows),snapshot,sha(here/'krp-root-manifest.json'),flush=True)
def run():
 begin=time.monotonic();deadline=begin+260
 mf=json.loads((here/'krp-root-manifest.json').read_text());starts=mf['starts'];out=here/'krp-root-games.jsonl'
 critical=[];seen=set()
 for x in json.loads((here/'practical-critical-raw.json').read_text()):
  k=orbit(chess.Board(x['fen']))
  if k not in seen:seen.add(k);critical.append(x)
 assert len(critical)==4
 parity=[];probe=[]
 with chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as orig,chess.engine.SimpleEngine.popen_uci([str(variant)],timeout=30) as attack,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as defend,tb() as table:
  for e in [orig,attack,defend]:configure(e,net)
  for i,s in enumerate(starts[:8]):
   b=chess.Board(s['fen']);outcomes=[]
   for e in [orig,attack]:
    q=e.play(b,chess.engine.Limit(nodes=20000),game=f'krp-parity-{i}',info=chess.engine.INFO_ALL);outcomes.append([q.move.uci(),*telemetry(q.info,q.move,20000)])
   assert outcomes[0]==outcomes[1];parity.append(outcomes[0])
  for i,x in enumerate(critical):
   b=chess.Board(x['fen']);at=b.turn
   for on in (0,1):
    attack.configure({'DiagKrpRootDepth':on});q=attack.play(b,chess.engine.Limit(nodes=20000),game=f'krp-known-{i}-{on}',info=chess.engine.INFO_ALL);n,cp,dep,al=telemetry(q.info,q.move,20000);c=b.copy();c.push(q.move);w,d=oracle(table,c,at);probe.append({'root_sha':hashlib.sha256(orbit(b)).hexdigest(),'on':on,'move':q.move.uci(),'after_wdl':w,'nodes':n,'score':cp,'depth':dep,'aligned':al})
  (here/'krp-root-probe.json').write_text(json.dumps({'status':'PASS_OFF_PARITY','parity_n':len(parity),'known_critical':probe},indent=2)+'\n')
  with out.open('x') as f:
   for i,s in enumerate(starts):
    for j in (0,1):
     on=(i+j)%2;attack.configure({'DiagKrpRootDepth':on})
     g=play(attack,defend,s,20000,'ROOT_KEEP' if on else 'BASE',table,deadline)
     if g['termination']=='deadline':print('DEADLINE',i,j,flush=True);return
     f.write(json.dumps(g,separators=(',',':'))+'\n');f.flush();os.fsync(f.fileno())
 print('COMPLETE',48,sha(out),'wall_s',time.monotonic()-begin,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['freeze','run']);a=p.parse_args()
 if a.mode=='freeze':freeze()
 else:run()
