"""E070 newly computed own 80k vs existing 20k exact matched *fresh-only*
E050 true-history labels; no old corpus/transfer/protected or official claims.
Separate source/label contract and fail-closed membership, no training in this job.
"""
from pathlib import Path
import collections,json,hashlib,numpy as np,chess,sys,csv,subprocess,concurrent.futures,os,time
P=Path(__file__).resolve().parent;B=P.parents[1];F=P.parent/'fresh-pilot';T=B/'gen17-pipeline-audit-20261225/tools'
sys.path[:0]=[str(B/'bt-feature-audit/h512-ab-match'),str(T)];from opening_keys import digest;import nnue_pack as pk
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
def js(r):return json.dumps(r,sort_keys=True,separators=(',',':'))+'\n'
def atomic(p,s):t=p.with_suffix(p.suffix+'.tmp');t.write_text(s);os.replace(t,p)
gf=F/'FRESH-RESEARCH-GATE.json';assert sha(gf)=='6f84457a69642d58bf7f2a8abf437f30c608bf2a364a8b971cdbe0c282653bf4';g=json.load(gf.open())
assert g['status']=='FRESH_RESEARCH_ONLY_E050_PASS' and g['fresh_only'] and g['isolated_research_training_authorized'] and g['owner_authorization']=='#8073358449' and len(g['unknown_historical_overlap'])==4 and not any(g[k]for k in('v10_research_gate_passed','production_gate_approved','champion_approved','global_historical_clearance'))
for f,k in [('FRESH-CONTRACT.json','source_contract_sha256'),('DATA-REPORT.json','data_report_sha256'),('MATCHED-ROWS.jsonl','matched_sha256'),('OPENINGS-PLAN.json','opening_plan_sha256')]:assert sha(F/f)==g[k]
oldpack=F/g['packs']['20000']['directory'];assert sha(oldpack/'manifest.json')==g['packs']['20000']['manifest_sha256'] and pk.verify_pack(oldpack)['rows']==g['matched_rows']
assert sha(Path(pk.__file__))=='26bcb373825c06a922416d7607b8913109126fb4b74288adf60acb6bdef97553'
base=B/'gen17-recovery/gen13-c0.bnn';driver=B/'gen17-night/deep_teacher_history'
assert sha(base)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'and sha(driver)=='4f3dbc0f9477542e7bdfc7618add0c2811b59b4661f758ef5e39dc9c071dc30c'
rows=list(map(json.loads,(F/'MATCHED-ROWS.jsonl').open()));assert len(rows)==3511 and collections.Counter(r['split']for r in rows)==g['matched_rows']
assert len({r['id']for r in rows})==len(rows)==len({r['canonical_sha256']for r in rows})
trgame={q['game_id']for q in rows if q['split']=='train'};vagame={q['game_id']for q in rows if q['split']=='validation'};assert not trgame&vagame
# Revalidate all source exact full history and pack membership against actual prior receipt.
games={q['game_id']:q for q in map(json.loads,(F/'COMPLETE-GAMES.jsonl').open())}
plies=0
for q in rows:
 assert q['game_id']in games and q['actual20000']==20000 and q['wdl']==255
 b=chess.Board()
 for u in q['history_moves']:
  m=chess.Move.from_uci(u);assert b.is_legal(m);b.push(m);plies+=1
 assert b.fen(en_passant='fen')==q['true_fen']and digest(b)==q['canonical_sha256']and chess.Move.from_uci(q['best20000']) in b.legal_moves
for split in ('train','validation'):
 src=(oldpack/f'{split}-000.btd').read_bytes();rs=[q for q in rows if q['split']==split];assert len(src)==32*len(rs)
 for i,q in enumerate(rs):
  b=chess.Board(q['true_fen']);assert src[32*i:32*i+32]==pk.pack_board(b,max(-1000,min(1000,q['label20000'])),255,q['index'])
contract=dict(scope='E070 newly computed own 80k labels for existing exact authorized E050 fresh source rows. Original 20k retained, identical membership across newly matched subset; no 200k reference used as training target; no production/old historical gate or raw transfer.',owner_authorization='#8073358449',source_gate_sha256=sha(gf),source_matched_sha256=sha(F/'MATCHED-ROWS.jsonl'),source_contract_sha256=g['source_contract_sha256'],old_20k_pack_sha256=sha(oldpack/'manifest.json'),teacher_binary_sha256=sha(driver),teacher_net_sha256=sha(base),teacher_nodes=[20000,80000],rows=len(rows),full_legal_history_plies=plies,actual_profile=json.load((F/'FRESH-CONTRACT.json').open())['label_profile'],workers=6,wdl=255,wdl_lambda=0,cp_clip=1000,matched_rule='Retain only common legal exact-node depth>=2 nonmate 80k; exclude from BOTH arms otherwise, preserve source row order and game split, minimum2048 train/256 dev, byte identity except cp. Training gate only after actual label oversight and quality check on existing fresh E055 correlated 200k DEV ONLY.',unknown_historical_overlap=g['unknown_historical_overlap'],global_historical_clearance=False,production_gate_approved=False,champion_approved=False)
atomic(P/'FRESH80K-CONTRACT.json',js(contract));print('ACTUAL SOURCE PRECHECK',len(rows),plies,flush=True)
t=time.monotonic()
def run(i):
 d=P/f'worker{i}';d.mkdir();rs=rows[i::6];inp=d/'INPUT.txt';inp.write_text(''.join(f"{r['id']} {' '.join(r['history_moves'])}\n"for r in rs));raw=d/'RAW.tsv'
 with inp.open('rb')as a,raw.open('wb')as b,(d/'STDERR.log').open('wb')as c:
  p=subprocess.Popen([str(driver),str(base),'80000'],stdin=a,stdout=b,stderr=c);atomic(d/'PID.json',js({'pid':p.pid,'worker':i}));print('ACTUAL 80K WORKER',i,p.pid,len(rs),flush=True);code=p.wait()
 assert code==0
 out=list(csv.DictReader(raw.open(),delimiter='\t'));assert len(out)==len(rs)and [int(x['position'])for x in out]==[r['id']for r in rs]
 rec=dict(worker=i,pid=p.pid,rows=len(rs),input_sha256=sha(inp),raw_sha256=sha(raw),exit=code,actual_nodes=sum(int(z['actual_nodes'])for z in out),teacher_binary_sha256=sha(driver),teacher_net_sha256=sha(base));atomic(d/'RECEIPT.json',js(rec));print('ACTUAL 80K WORKER EXIT',i,rec['actual_nodes'],flush=True);return rec,rs,out
with concurrent.futures.ThreadPoolExecutor(max_workers=6)as x:ret=list(x.map(run,range(6)))
labels={};reject=collections.Counter()
for rec,rs,out in ret:
 for q,z in zip(rs,out):
  assert int(z['position'])==q['id']and 0<int(z['actual_nodes'])<=80000 and chess.Move.from_uci(z['bestmove']) in chess.Board(q['true_fen']).legal_moves
  if int(z['actual_nodes'])!=80000 or int(z['depth'])<2:reject['nonexact_or_depth']+=1;continue
  if abs(int(z['score']))>=31872:reject['mate']+=1;continue
  labels[q['id']]=z
kept=[dict(q,label80000=int(labels[q['id']]['score']),best80000=labels[q['id']]['bestmove'],actual80000=80000)for q in rows if q['id']in labels];splits=collections.Counter(q['split']for q in kept);assert splits['train']>=2048 and splits['validation']>=256 and len(kept)+sum(reject.values())==len(rows)
atomic(P/'MATCHED-FRESH80K-ROWS.jsonl',''.join(js(r)for r in kept))
# Actual existing dev-only ref (never included as 200k train labels).
reference={}
for i in range(6):
 d=F/'dev-reference'/f'worker{i}';r=json.load((d/'RECEIPT.json').open());raw=d/'RAW.tsv';assert sha(raw)==r['raw_sha256']
 for z in csv.DictReader(raw.open(),delimiter='\t'):
  if int(z['actual_nodes'])==200000 and int(z['depth'])>=2 and abs(int(z['score']))<31872:reference[int(z['position'])]=z
assert len(reference)==493
common=[q for q in kept if q['split']=='validation'and q['id']in reference];assert len(common)>=256
groups=collections.defaultdict(list);e20=[];e80=[];agree20=agree80=0
for i,q in enumerate(common):
 z=reference[q['id']];y=int(z['score']);e20.append(abs(q['label20000']-y));e80.append(abs(q['label80000']-y));agree20+=q['best20000']==z['bestmove'];agree80+=q['best80000']==z['bestmove'];groups[q['game_id']].append(i)
delta=np.array(e80)-np.array(e20);arr=list(groups.values());rng=np.random.default_rng(202612251930);means=[]
for _ in range(4000):
 ix=rng.integers(0,len(arr),len(arr));means.append(float(np.mean(delta[np.concatenate([arr[j]for j in ix])])))
ci=[float(x)for x in np.quantile(means,[.025,.975])];quality=dict(scope='Existing same-Gen13 200k correlated dev-only reference; no 200k training labels or objective truth',rows=len(common),game_clusters=len(groups),mae20k=float(np.mean(e20)),mae80k=float(np.mean(e80)),delta80k_minus20k=float(delta.mean()),cluster95=ci,bestmove_agree20k=agree20,bestmove_agree80k=agree80,label_quality_gate=bool(ci[1]<0))
# separate pack materialization, only common actual valid source, not historical gates.
packs={}
for arm in (20000,80000):
 out=P/f'RESEARCH-ONLY-E070-pack-{arm}';out.mkdir(exist_ok=False);files=[];ordered={}
 for split in ('train','validation'):
  rs=[q for q in kept if q['split']==split];mem=bytearray();binding=hashlib.sha256()
  for q in rs:
   b=chess.Board(q['true_fen']);cp=max(-1000,min(1000,q[f'label{arm}']));record=pk.pack_board(b,cp,255,q['index']);z=pk.unpack_record(record);assert z['pieces']==b.piece_map()and z['score_cp']==cp and z['wdl']==255 and z['game_index']==q['index']
   mem.extend(record);binding.update((q['game_id']+' '+q['canonical_sha256']+'\n').encode())
  f=out/f'{split}-000.btd';f.write_bytes(mem);files.append(dict(file=f.name,split=split,rows=len(rs),sha256=sha(f)));ordered[split]=binding.hexdigest()
 m=dict(schema=pk.SCHEMA,format='BTDATA1',record_bytes=32,label_source='own',dedup='network',rows=dict(splits),files=files,research_only=True,isolated_fresh_E070=True,source_E050_gate_sha256=sha(gf),production_gate_approved=False,champion_approved=False,contract_sha256=sha(P/'FRESH80K-CONTRACT.json'),teacher_nodes=arm,teacher_gen13_sha256=sha(base),wdl_lambda=0,unknown_historical_overlap=g['unknown_historical_overlap'],ordered_ids=ordered)
 atomic(out/'manifest.json',js(m));assert pk.verify_pack(out)['rows']==dict(splits);packs[str(arm)]=dict(directory=out.name,manifest_sha256=sha(out/'manifest.json'),files=files,ordered_ids=ordered)
for split in ('train','validation'):
 a=(P/packs['20000']['directory']/f'{split}-000.btd').read_bytes();b=(P/packs['80000']['directory']/f'{split}-000.btd').read_bytes();assert len(a)==len(b) and all(a[i:i+24]==b[i:i+24]and a[i+26:i+32]==b[i+26:i+32] for i in range(0,len(a),32))
gate=dict(status='FRESH_ONLY_E070_MATCHED_LABEL_GATE_PASS',scope='E050 authorized exact fresh rows only, new matched 80k/20k label-depth research; no historical gate or training automatically started',source_gate_sha256=sha(gf),contract_sha256=sha(P/'FRESH80K-CONTRACT.json'),matched_sha256=sha(P/'MATCHED-FRESH80K-ROWS.jsonl'),worker_receipts=[r for r,_,_ in ret],matched_rows=dict(splits),packs=packs,actual_nodes=sum(r['actual_nodes']for r,_,_ in ret),excluded=dict(reject),label_quality=quality,quality_gate=quality['label_quality_gate'],same_membership_as_original_E050=len(kept)==len(rows),unknown_historical_overlap=g['unknown_historical_overlap'],global_historical_clearance=False,v10_research_gate_passed=False,production_gate_approved=False,champion_approved=False,wall_s=time.monotonic()-t)
atomic(P/'FRESH80K-GATE.json',js(gate));print('ACTUAL FRESH80K',dict(matched=gate['matched_rows'],nodes=gate['actual_nodes'],exclusions=gate['excluded'],quality=quality),flush=True)
