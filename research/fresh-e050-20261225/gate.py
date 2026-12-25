"""E050 separate, expressly authorized newly generated research-only source gate.
NOT V10-RESEARCH_GATE; never accepts E045/normbig or old games; no official or Champion clearance.
"""
from pathlib import Path
import collections,json,hashlib,numpy as np,chess,chess.pgn,sys,csv,os,time
P=Path(__file__).resolve().parent;B=P.parents[1]
sys.path[:0]=[str(B/'bt-feature-audit/h512-ab-match'),str(B/'gen17-pipeline-audit-20261225/tools')]
from opening_keys import digest
import nnue_pack as pk
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def js(r):return json.dumps(r,sort_keys=True,separators=(',',':'))+'\n'
def seq(rs):h=hashlib.sha256();[h.update(js(x).encode())for x in rs];return h.hexdigest()
def atomic(p,s):t=p.with_suffix(p.suffix+'.tmp');t.write_text(s);os.replace(t,p)
t0=time.monotonic()
contract=json.load((P/'FRESH-CONTRACT.json').open());rep=json.load((P/'DATA-REPORT.json').open());panel=json.load((P/'OPENINGS-PLAN.json').open())
assert contract['owner_authorization']=='#8073358449'and contract['run_id']=='DOT-E050-FRESH-20261225T1824Z' and contract['seed0']==2600150000 and contract['attempted_games']==3600 and contract['teacher_nodes']==[2500,20000]and contract['wdl_lambda']==0 and contract['wdl']==255
assert contract['global_historical_clearance']is False and contract['production_gate_approved']is False and contract['champion_approved']is False and not rep['training_authorized'] and not rep['production_training_started']
assert contract['unknown_historical_overlap']==panel['missing']==rep['unknown_historical_overlap'] and len(contract['unknown_historical_overlap'])==4
assert sha(P/'FRESH-CONTRACT.json')==rep['contract_sha256']and sha(P/'OPENINGS-PLAN.json')==contract['pre_registered_test_plan_sha256']
for f,h in contract['raw_source_hashes'].items():assert sha(B/f)==h
assert sha(Path(pk.__file__))=='26bcb373825c06a922416d7607b8913109126fb4b74288adf60acb6bdef97553'
known=panel['known_lists'];arr=[]
for f,h in known.items():p=B/f;assert sha(p)==h;arr.append(np.fromfile(p,'<u8'))
union=np.unique(np.concatenate(arr));assert len(union)==contract['known_exclusion_union_count']and hashlib.sha256(union.astype('<u8').tobytes()).hexdigest()==contract['known_exclusion_union_sha256']
prior=set()
for f,h in panel['prior_source_hashes'].items():
 p=B/f;assert sha(p)==h
 if p.suffix=='.jsonl':
  for l in p.open():
   q=json.loads(l)
   if 'network_symmetry_sha256'in q:prior.add(q['network_symmetry_sha256'])
   if 'suffix_keys'in q:prior.update(q['suffix_keys'])
 elif p.suffix=='.tsv':
  for l in p.open():
   try:prior.add(digest(chess.Board(l.split('\t')[0])))
   except ValueError:pass
 elif p.suffix=='.pgn':
  with p.open()as f:
   while True:
    pg=chess.pgn.read_game(f)
    if pg is None:break
    assert not pg.errors;b=pg.board();prior.add(digest(b))
    for m in pg.mainline_moves():assert b.is_legal(m);b.push(m);prior.add(digest(b))
assert len(prior)==panel['local_prior_keys']
def excluded(k):
 v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],'little'));i=np.searchsorted(union,v)
 return k in prior or (i<len(union)and union[i]==v)
test=set();tests={}
for arm,count in [('node-screen',128),('time-confirm',256)]:
 f=P/f'{arm}-openings.jsonl';assert sha(f)==panel['opening_sha256'][arm]
 rs=list(map(json.loads,f.open()));assert len(rs)==count;tests[arm]=rs
 for q in rs:
  b=chess.Board();keys=[]
  assert len(q['moves_uci'])==12
  for i,u in enumerate(q['moves_uci']):
   m=chess.Move.from_uci(u);assert b.is_legal(m);b.push(m)
   if i+1>=10:keys.append(digest(b))
  assert keys==q['suffix_keys']and q['opening_key']==keys[-1]and b.fen(en_passant='fen')==q['fen']
  for k in keys:assert k not in test and not excluded(k);test.add(k)
assert len(test)==1152
for f,h in [('JOBS.jsonl',rep['job_sha256']),('COMPLETE-GAMES.jsonl',rep['complete_games_sha256']),('FROZEN-ROWS.jsonl',rep['frozen_sha256']),('MATCHED-ROWS.jsonl',rep['matched_sha256'])]:assert sha(P/f)==h
jobs=list(map(json.loads,(P/'JOBS.jsonl').open()));assert [j['index']for j in jobs]==list(range(contract['seed0'],contract['seed0']+3600)) and len({j['opening_key']for j in jobs})==3600
allraw={};actualgame=actualscout=0
for i,r in enumerate(rep['game_receipts']):
 d=P/f'gworker{i}';assert r==json.load((d/'RECEIPT.json').open())and r['worker']==i and r['exit']==0 and r['input_sha256']==sha(d/'INPUT.txt') and r['raw_sha256']==sha(d/'RAW.jsonl')
 assert r['producer_sha256']==contract['raw_source_hashes']['gen17-night/selfplay_equalgame_scout_realized_noteacher'] and r['network_sha256']==contract['raw_source_hashes']['gen17-recovery/gen13-c0.bnn']
 expected=jobs[i::6];inp=(d/'INPUT.txt').read_text();assert inp==''.join(str(j['index'])+' '+' '.join(j['opening'])+'\n'for j in expected)
 raw=list(map(json.loads,(d/'RAW.jsonl').open()));assert len(raw)==len(expected)==r['rows']
 for j,q in zip(expected,raw):
  assert q['index']==j['index']not in allraw and q['moves'][:12]==j['opening'] and not q['samples'] and q['stats']['nodes_sampled']==q['stats']['searches_sampled']==0 and q['stats']['nodes_are_real']
  actualgame+=q['stats']['nodes_fast'];actualscout+=q['stats']['nodes_scout'];assert q['stats']['nodes_fast']<=2500*q['stats']['searches_fast']
  allraw[q['index']]=q
assert len(allraw)==3600 and actualgame==rep['actual_game_nodes']and actualscout==rep['actual_scout_nodes']
games={q['game_id']:q for q in map(json.loads,(P/'COMPLETE-GAMES.jsonl').open())}
frozen=list(map(json.loads,(P/'FROZEN-ROWS.jsonl').open()));assert [q['id']for q in frozen]==list(range(len(frozen)))
by=collections.defaultdict(list);keys=set()
for q in frozen:
 assert q['canonical_sha256']not in keys and not excluded(q['canonical_sha256']) and q['canonical_sha256']not in test
 assert q['game_id']==f'FRESH-E050-{q["index"]}'and q['game_id']in games
 keys.add(q['canonical_sha256']);by[q['game_id']].append(q)
plies=0
for gid,qs in by.items():
 g=games[gid];q=allraw[g['index']];assert g['moves']==q['moves'] and g['original_game_raw_sha256']==hashlib.sha256(js(q).encode()).hexdigest() and g['termination']==q['over'] and q['stats']['scout_accepted']and q['stats']['nodes_scout']==20000
 split='validation'if hashlib.sha256(f'FRESH-E050-SPLIT:{gid}'.encode()).digest()[0]<52 else 'train'
 assert g['split']==split and all(x['split']==split and x['game_sha256']==hashlib.sha256(js(g).encode()).hexdigest()for x in qs)
 selected={x['ply']:x for x in qs};assert len(selected)==len(qs)<=4
 ps=sorted(selected);assert all(b-a>=12 for a,b in zip(ps,ps[1:]))
 b=chess.Board()
 for i,u in enumerate(g['moves']):
  m=chess.Move.from_uci(u);assert b.is_legal(m);b.push(m)
  if i+1>=10:assert digest(b)not in test
  if i+1 in selected:
   x=selected[i+1];assert b.fen(en_passant='fen')==x['true_fen']and digest(b)==x['canonical_sha256'] and x['history_moves']==g['moves'][:i+1] and not b.is_game_over()and not b.is_repetition(3)
  plies+=1
 result=b.result(claim_draw=False)
 if result=='*'and(b.is_repetition(3)or b.is_fifty_moves()):result='1/2-1/2'
 assert result==g['result']!='*' and q['over'] not in ('threefold-next','50claim','ply-limit','opening_rejected')
# Verify exact label outputs including discarded rows and match only on both arms.
actual=0;labels={}
for i in range(6):
 data=frozen[i::6];d=P/f'lworker{i}';inp=d/'INPUT.txt';assert inp.read_text()==''.join(str(q['id'])+' '+' '.join(q['history_moves'])+'\n'for q in data)
 for budget in (2500,20000):
  r=json.load((d/f'RECEIPT-{budget}.json').open());assert r in rep['label_receipts']and r['rows']==len(data)and r['worker']==i and r['budget']==budget and r['exit']==0 and r['input_sha256']==sha(inp)and r['input_binding_sha256']==seq(data)and r['raw_sha256']==sha(d/f'RAW-{budget}.tsv') and r['producer_sha256']==contract['raw_source_hashes']['gen17-night/deep_teacher_history'] and r['net_sha256']==contract['raw_source_hashes']['gen17-recovery/gen13-c0.bnn']
  raw=list(csv.DictReader((d/f'RAW-{budget}.tsv').open(),delimiter='\t'));assert len(raw)==len(data)
  assert sum(int(z['actual_nodes'])for z in raw)==r['actual_nodes'];actual+=r['actual_nodes']
  for x,z in zip(data,raw):
   assert int(z['position'])==x['id']and 0<int(z['actual_nodes'])<=budget and int(z['depth'])>=1 and chess.Move.from_uci(z['bestmove'])in chess.Board(x['true_fen']).legal_moves
   labels[x['id'],budget]=z
assert actual==rep['actual_teacher_nodes']
accepted=list(map(json.loads,(P/'MATCHED-ROWS.jsonl').open()));taken={r['id']:r for r in accepted};assert len(taken)==len(accepted)
for x in frozen:
 a,b=labels[x['id'],2500],labels[x['id'],20000]
 keep=int(a['actual_nodes'])==2500 and int(b['actual_nodes'])==20000 and int(a['depth'])>=2 and int(b['depth'])>=2 and abs(int(a['score']))<31872 and abs(int(b['score']))<31872
 assert keep==(x['id']in taken)
 if keep:
  r=taken[x['id']];assert all(r[k]==v for k,v in x.items()) and r['label2500']==int(a['score'])and r['label20000']==int(b['score'])and r['best2500']==a['bestmove']and r['best20000']==b['bestmove']and r['actual2500']==2500 and r['actual20000']==20000 and r['wdl']==255
splits=collections.Counter(q['split']for q in accepted);assert splits==rep['matched_split']and splits['train']>=2048 and splits['validation']>=256
tr={q['game_id']for q in accepted if q['split']=='train'};va={q['game_id']for q in accepted if q['split']=='validation'};assert not tr&va
# Actual isolated pack materialization ONLY after all above pass (new fresh data). Separate identity and scope, never V10 gate receipt.
packs={}
for arm in (2500,20000):
 out=P/f'RESEARCH-ONLY-E050-pack-{arm}';assert not out.exists();out.mkdir()
 files=[];ordered={}
 for split in ('train','validation'):
  rs=[q for q in accepted if q['split']==split];mem=bytearray();binding=hashlib.sha256()
  for q in rs:
   b=chess.Board(q['true_fen']);cp=max(-1000,min(1000,q[f'label{arm}']));record=pk.pack_board(b,cp,255,q['index'])
   z=pk.unpack_record(record);assert z['pieces']==b.piece_map()and z['score_cp']==cp and z['wdl']==255 and z['game_index']==q['index']
   mem.extend(record);binding.update((q['game_id']+' '+q['canonical_sha256']+'\n').encode())
  f=out/f'{split}-000.btd';f.write_bytes(mem);files.append(dict(file=f.name,split=split,rows=len(rs),sha256=sha(f)));ordered[split]=binding.hexdigest()
 m=dict(schema=pk.SCHEMA,format='BTDATA1',record_bytes=32,label_source='own',dedup='network',rows=dict(splits),files=files,research_only=True,isolated_fresh_E050=True,production_gate_approved=False,champion_approved=False,contract_sha256=sha(P/'FRESH-CONTRACT.json'),data_report_sha256=sha(P/'DATA-REPORT.json'),teacher_nodes=arm,teacher_gen13_sha256=contract['raw_source_hashes']['gen17-recovery/gen13-c0.bnn'],wdl_lambda=0,unknown_historical_overlap=contract['unknown_historical_overlap'],ordered_ids=ordered)
 atomic(out/'manifest.json',js(m));check=pk.verify_pack(out);assert check['rows']==dict(splits)
 packs[str(arm)]=dict(directory=out.name,manifest_sha256=sha(out/'manifest.json'),files=files,ordered_ids=ordered)
for split in ('train','validation'):
 a=(P/packs['2500']['directory']/f'{split}-000.btd').read_bytes();b=(P/packs['20000']['directory']/f'{split}-000.btd').read_bytes()
 assert len(a)==len(b) and all(a[i:i+24]==b[i:i+24]and a[i+26:i+32]==b[i+26:i+32] for i in range(0,len(a),32))
gate=dict(status='FRESH_RESEARCH_ONLY_E050_PASS',owner_authorization=contract['owner_authorization'],run_id=contract['run_id'],fresh_only=True,isolated_research_training_authorized=True,v10_research_gate_passed=False,production_gate_approved=False,champion_approved=False,global_historical_clearance=False,unknown_historical_overlap=contract['unknown_historical_overlap'],source_contract_sha256=sha(P/'FRESH-CONTRACT.json'),data_report_sha256=sha(P/'DATA-REPORT.json'),matched_sha256=sha(P/'MATCHED-ROWS.jsonl'),opening_plan_sha256=sha(P/'OPENINGS-PLAN.json'),known_exclusion_count=len(union),known_exclusion_hits=0,prior_exclusion_hits=0,train_dev_game_and_canonical_overlap=0,fresh_test_suffix_overlap=0,independent_full_legal_plies=plies,matched_rows=dict(splits),verified_actual_teacher_nodes=actual,packs=packs,audit_wall_s=time.monotonic()-t0)
atomic(P/'FRESH-RESEARCH-GATE.json',js(gate));print('FRESH-ONLY RESEARCH GATE',json.dumps(gate,indent=2),flush=True)
