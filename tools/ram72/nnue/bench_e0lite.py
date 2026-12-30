"""Cloud-only P0 runtime cost pilot on synthetic fixed-node starts, no labels/train/Elo."""
import chess,chess.engine,pathlib,time,json,random,statistics,hashlib
p=pathlib.Path(__file__).parent
exe=p/'e0lite-build/blackthink';net=p.parent/'night/handover-g3/g3-e04.bnn';z=p/'e0lite-smoke-20261230/el-zero.bnn'
positions=['rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1','r3k2r/pp3ppp/8/8/3P4/8/PP3PPP/R3K2R w KQkq - 0 1','8/5p2/5k2/3P4/8/8/8/K7 w - - 0 1','r2q1rk1/ppp2ppp/2npbn2/8/3PP3/2N1BN2/PPP2PPP/R2Q1RK1 w - - 0 10','8/8/4k3/3p4/3P4/4K3/8/8 w - - 0 1','r3k2r/1pp2ppp/p1n1b3/3pq3/3P4/2P1BN2/PP3PPP/R2Q1RK1 w kq - 0 12']
assert all(chess.Board(f).is_valid() for f in positions)
rng=random.Random(3700);jobs=[(rep,i) for rep in range(3) for i in range(len(positions))];rng.shuffle(jobs);rows=[]
for rep,i in jobs:
 order=[('BTN4',net),('BTE0_ZERO',z)];rng.shuffle(order);pair={}
 for tag,path in order:
  with chess.engine.SimpleEngine.popen_uci(str(exe.resolve()),timeout=20) as e:
   e.configure({'EvalFile':str(path.resolve()),'Threads':1,'Hash':64})
   b=chess.Board(positions[i]);t=time.monotonic();rr=e.play(b,chess.engine.Limit(nodes=200000),info=chess.engine.INFO_ALL);wall=time.monotonic()-t
   assert rr.move in b.legal_moves
   pair[tag]={'nodes':rr.info['nodes'],'seconds':wall,'move':rr.move.uci(),'cp':str(rr.info['score']),'uci_nps':rr.info.get('nps')}
 a,b=pair['BTN4'],pair['BTE0_ZERO'];assert a['move']==b['move'] and a['cp']==b['cp'] and a['nodes']==b['nodes'],(rep,i,pair)
 rows.append({'rep':rep,'position':i,'pair':pair})
ratios=[r['pair']['BTN4']['seconds']/r['pair']['BTE0_ZERO']['seconds'] for r in rows]
totals={tag:sum(r['pair'][tag]['nodes'] for r in rows)/sum(r['pair'][tag]['seconds'] for r in rows) for tag in ('BTN4','BTE0_ZERO')}
report={'scope':'synthetic fixed-node tech cost only EVAL_ONLY','pairs':len(rows),'all_moves_scores_nodes_equal':True,'nodes_per_wall_second':totals,'ratio_weighted':totals['BTE0_ZERO']/totals['BTN4'],'pair_ratio_median':statistics.median(ratios),'rows':rows,'limitation':'E0-Lite zero rows only, includes wall UCI launch excluded; cloud contention and synthetic positions, no game strength.'}
(p/'e0lite-bench.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print({k:v for k,v in report.items() if k!='rows'})
