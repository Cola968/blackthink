"""Development-only depth study: fixed preexisting game-disjoint devval, no NNUE training or external Elo."""
import json,hashlib,pathlib,subprocess,concurrent.futures,time,collections
import numpy as np,chess
P=pathlib.Path(__file__).parent.resolve();D=P/'GEN17-DEEP-TEACHER-10K-QUARANTINE'
h=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
rp=D/'REPORT.json';assert h(rp)=='9befff9cda81fe238ccc572dfad5d827f15dce3724027232c5abd3fc57697d0c';r=json.loads(rp.read_text())
assert not r['training_authorized'] and h(D/'FROZEN-COHORT.jsonl')==r['files']['FROZEN-COHORT.jsonl']
for n in ('40000','160000'):assert h(D/f'RAW-{n}.jsonl')==r['files'][f'RAW-{n}.jsonl']
A=D/'INDEPENDENT-AUDIT.json';assert h(A)=='1d495f5a838bdc1b330372aae173532402b1807012683d5256a8368ceb2cba90'
E=P/'deep_teacher_history';N=P.parent/'gen17-recovery/gen13-c0.bnn';assert h(E)==r['driver_sha256'] and h(N)==r['teacher_sha256']
co=[json.loads(l) for l in (D/'FROZEN-COHORT.jsonl').open()];a=[json.loads(l) for l in (D/'RAW-40000.jsonl').open()];b=[json.loads(l) for l in (D/'RAW-160000.jsonl').open()]
idx=[x['index'] for x in co if x['split']=='devval'];assert len(idx)==1250==len({co[i]['game_id'] for i in idx})
for i in idx:
 x=co[i];assert (a[i]['nodes'],a[i]['depth'],a[i]['move'],a[i]['cp'])==(x['actual_nodes'],x['depth'],x['bestmove'],x['teacher_cp_stm'])
 board=chess.Board()
 for move in x['history_moves']:board.push_uci(move)
 assert board.fen(en_passant='legal')==x['fen']
out=P/'GEN17-DEEP-DEVVAL-REFERENCE-1250-TECHNICAL';out.mkdir(exist_ok=False)
f=out/'FROZEN-INDEX.json';f.write_text(json.dumps({'status':'DEVELOPMENT_ONLY_NO_TRAIN_OR_EXTERNAL_MATCH','source_report_sha256':h(rp),'source_independent_audit_sha256':h(A),'indices':idx,'selection':'all original 1250 devval rows, before any deeper-arm filter'},indent=2));print('FROZEN',h(f),flush=True)
dct={40000:{i:a[i] for i in idx},160000:{i:b[i] for i in idx}};tele={}
for cap in (80000,400000):
 def work(k):
  q=subprocess.check_output([str(E),str(N),str(cap)],input=''.join(f"{i} {' '.join(co[i]['history_moves'])}\n" for i in idx[k::4]),text=True)
  return [l.split('\t') for l in q.strip().splitlines()[1:]]
 start=time.monotonic()
 with concurrent.futures.ThreadPoolExecutor(4) as ex:res=sum(ex.map(work,range(4)),[])
 res.sort(key=lambda x:int(x[0]));assert [int(x[0]) for x in res]==idx
 rows=[dict(idx=int(i),nodes=int(n),depth=int(d),move=m,cp=int(c),ns=int(t)) for i,n,d,m,c,t in res]
 for x in rows:assert chess.Move.from_uci(x['move']) in chess.Board(co[x['idx']]['fen']).legal_moves
 dest=out/f'RAW-{cap}.jsonl';dest.write_text(''.join(json.dumps(x,sort_keys=True)+'\n' for x in rows));tele[cap]={'nodes':sum(x['nodes'] for x in rows),'elapsed_s':time.monotonic()-start,'sha256':h(dest)}
 print('BUDGET',cap,tele[cap],flush=True);dct[cap]={x['idx']:x for x in rows}
common=[i for i in idx if all(dct[cap][i]['nodes']==cap and dct[cap][i]['depth']>0 and abs(dct[cap][i]['cp'])<10000 for cap in dct)]
rng=np.random.default_rng(2026122550);stats={}
for phase in ('all','opening','middlegame','endgame'):
 for cpbin in ('all','abs40k_lt100','abs40k_100to300','abs40k_ge300'):
  ii=[i for i in common if (phase=='all' or co[i]['phase']==phase) and (cpbin=='all' or (cpbin=='abs40k_lt100' and abs(a[i]['cp'])<100) or (cpbin=='abs40k_100to300' and 100<=abs(a[i]['cp'])<300) or (cpbin=='abs40k_ge300' and abs(a[i]['cp'])>=300))]
  if len(ii)<20:continue
  gold=np.array([dct[400000][i]['cp'] for i in ii]);result={'games':len(ii)};err={}
  for cap in (40000,80000,160000):
   cp=np.array([dct[cap][i]['cp'] for i in ii]);e=np.abs(cp-gold);err[cap]=e
   result[str(cap)]={'MAE_cp':float(e.mean()),'median_cp':float(np.median(e)),'sign_conflict':int(np.sum(cp*gold<0)),'bestmove_disagreement':sum(dct[cap][i]['move']!=dct[400000][i]['move'] for i in ii)}
  for x,y in ((40000,80000),(80000,160000),(40000,160000)):
   d=err[y]-err[x];boot=[]
   for _ in range(50):
    ss=rng.integers(0,len(ii),size=(100,len(ii)));boot.extend(d[ss].mean(axis=1).tolist())
   result[f'{y}-{x}']={'paired_delta_cp':float(d.mean()),'paired95':np.quantile(boot,[.025,.975]).tolist()}
  stats[phase+'/'+cpbin]=result
counts={str(cap):{'nonexact_nodes':sum(dct[cap][i]['nodes']!=cap for i in idx),'mate_score_or_incomplete':sum(abs(dct[cap][i]['cp'])>=10000 or dct[cap][i]['depth']<=0 for i in idx)} for cap in dct}
report={'status':'TECHNICAL_DEVVAL_SAME_ENGINE_AGREEMENT_ONLY','training_authorized':False,'source_report_sha256':h(rp),'source_audit_sha256':h(A),'frozen_index_sha256':h(f),'rows':len(idx),'common_exact_nonmate_games':len(common),'counts':counts,'stats':stats,'actual_new_telemetry':tele,'note':'1250 prior devval rows, NOT new independent holdout; no use in training or external matches. 400k same Gen13 reference is correlated, not chess truth or Elo. Phase/score subgroups exploratory; no label gating changes.'}
g=out/'REPORT.json';g.write_text(json.dumps(report,indent=2));print(h(g),json.dumps({'counts':counts,'common':len(common),'all':stats['all/all']}))
