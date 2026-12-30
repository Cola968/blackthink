"""Fixed-node, exact-tree overhead study on frozen pre-existing EVAL_ONLY histories."""
import argparse,pathlib,json,random,time,statistics,hashlib,os,chess,chess.engine,numpy as np
p=pathlib.Path(__file__).parent.resolve()
a=argparse.ArgumentParser();a.add_argument('--arm',choices=['kz','pl','el','rook'],required=True);a.add_argument('--out',required=True);args=a.parse_args()
r=p.parent;manifest=r/'night/adaptive-eval-pilot-20261230/manifest.json';assert hashlib.sha256(manifest.read_bytes()).hexdigest()=='89a0bd8a6ea679f44f0db9989ff4b24572655c692a4e467e65210164dc51679b'
cfg={
'kz':(r/'kz-g3/blackthink-kz-diagnostic',r/'kz-g3/cost-bench/zero.bnn','BT_KZ_FORCE_ZERO_DIAGNOSTIC'),
'pl':(p/'p0lite-build/blackthink',p/'p0lite-smoke-20261230/zero.bnn',None),
'el':(p/'e0lite-build/blackthink',p/'e0lite-smoke-20261230/el-zero.bnn',None),
'rook':(r/'rook-expert-g3/build/blackthink',r/'rook-expert-g3/smoke-20261230/copied.bnn',None)}
exe,extra,force=cfg[args.arm];base=r/'night/handover-g3/g3-e04.bnn';assert all(x.exists() for x in [exe,extra,base])
m=json.loads(manifest.read_text());pool=[x for x in m['starts'] if x['split']=='verify']
rng=random.Random(3700123);selected=[]
classes=[('mid_balanced',8),('mid_imbalanced',8),('rook_pawn_rook',16)] if args.arm=='rook' else [('mid_balanced',8),('mid_imbalanced',8),('pawn',3),('rook_pawn_rook',4),('other_rook',3),('minor',2),('advantage',2),('defensive_proxy',2)]
for cat,n in classes:
 candidates=[x for x in pool if x['category']==cat];selected+=rng.sample(candidates,n)
assert len(selected)==32 and len({x['game_id'] for x in selected})==32
rng.shuffle(selected);rows=[];env=dict(os.environ)
if force:env[force]='1'
with chess.engine.SimpleEngine.popen_uci(str(exe),timeout=30,env=env) as A, chess.engine.SimpleEngine.popen_uci(str(exe),timeout=30,env=env) as B:
 A.configure({'EvalFile':str(base),'Threads':1,'Hash':64})
 B.configure({'EvalFile':str(extra),'Threads':1,'Hash':64})
 for x in selected:
  b=chess.Board()
  for m in x['history']:b.push(b.parse_uci(m))
  assert b.fen(en_passant='fen')==x['fen']
  pair={}
  order=[('A',A),('B',B)];rng.shuffle(order)
  for tag,e in order:
   if 'Clear Hash' in e.options:e.configure({'Clear Hash':None})
   t=time.monotonic();z=e.play(b,chess.engine.Limit(nodes=200000),game=object(),info=chess.engine.INFO_ALL);dt=time.monotonic()-t
   assert z.move in b.legal_moves
   pair[tag]={'move':z.move.uci(),'cp':str(z.info['score']),'nodes':z.info['nodes'],'seconds':dt}
  assert all(pair['A'][k]==pair['B'][k] for k in ('move','cp','nodes')),pair
  rows.append({'category':x['category'],'gid':x['game_id'],'orbit':x['feature_orbit'],'pair':pair})
def stats(rs):
 x=np.array([z['pair']['A']['seconds']/z['pair']['B']['seconds'] for z in rs]);rr=np.random.default_rng(3700);ci=np.quantile(np.median(x[rr.integers(0,len(x),(20000,len(x)))],axis=1),[.025,.975])
 sums={tag:sum(z['pair'][tag]['nodes'] for z in rs)/sum(z['pair'][tag]['seconds'] for z in rs) for tag in ('A','B')}
 return {'n':len(x),'median':float(np.median(x)),'paired_median_95':ci.tolist(),'weighted_nps':sums,'weighted_ratio':sums['B']/sums['A']}
report={'arm':args.arm,'scope':'EVAL_ONLY pre-existing held-out histories; no labels or training','fixed_nodes_limit':200000,'same_tree':True,'phase':{'all':stats(rows),'middle':stats([z for z in rows if z['category'].startswith('mid')]),'end':stats([z for z in rows if not z['category'].startswith('mid')])},'hashes':{str(x.name):hashlib.sha256(x.read_bytes()).hexdigest() for x in [exe,extra,base]},'rows':rows}
pathlib.Path(args.out).write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print({k:v for k,v in report.items() if k!='rows'})
