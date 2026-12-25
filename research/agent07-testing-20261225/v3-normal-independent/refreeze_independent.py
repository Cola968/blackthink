import sys,json,hashlib,struct,io,os,ast
from pathlib import Path
import numpy as np,chess,chess.pgn
root=Path(sys.argv[1]).resolve(); driver=Path(sys.argv[2]); review=Path(sys.argv[3]); output=Path(sys.argv[4])
sha=lambda p: hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
canon=lambda x: json.dumps(x,sort_keys=True,separators=(',',':')).encode()
h=lambda b: hashlib.sha256(b).hexdigest()
# Independently compute symmetric identity without python-chess transforms.
def key(b):
 p=[(sq,(0 if pc.color else 6)+pc.piece_type-1) for sq,pc in b.piece_map().items()]
 keys=[]
 for flip in (0,7,56,63):
  pairs=sorted((sq^flip,(code+6)%12 if flip&56 else code) for sq,code in p)
  occupied=sum(1<<sq for sq,_ in pairs); buf=bytearray(16)
  for i,(_,code) in enumerate(pairs): buf[i//2]|=code<<(4*(i%2))
  keys.append(struct.pack('<Q',occupied)+buf+bytes([int(not b.turn)^bool(flip&56)]))
 return h(min(keys))
def need(ok,msg):
 if not ok: raise ValueError(msg)
# Check independent key implementation against original's function on 500 legal random positions.
sys.path.insert(0,str(root/'bt-feature-audit/h512-ab-match')); from opening_keys import digest
import random
r=random.Random(813729); b=chess.Board()
for i in range(500):
 need(key(b)==digest(b),'identity mismatch')
 if not list(b.legal_moves): b=chess.Board()
 else: b.push(r.choice(list(b.legal_moves)))
# Read exact declared pins without running driver.
pins={}; declarations={}; tree=ast.parse(driver.read_text())
for n in tree.body:
 if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('PINS','AG07_EXTRA','AG07_WHOLE','RUN','PIN_PLAN','PIN_PRODUCE'):
  declarations[n.targets[0].id]=ast.literal_eval(n.value)
  if n.targets[0].id=='PINS':pins.update(declarations['PINS'])
 if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Attribute) and isinstance(n.value.func.value,ast.Name) and n.value.func.value.id=='PINS':pins.update(ast.literal_eval(n.value.args[0]))
a=json.load(open(review)); need(a['schema']=='AG05_AG07_EXCLUSION_REFREEZE_V1' and a['source_run']==declarations['RUN'] and a['old_E077_status']=='BLOCK' and a['historical_unknowns_still_block'] is True,'review identity')
need(a['additional_test_refs']==declarations['AG07_EXTRA'] and a['whole_game_u64_refs']==declarations['AG07_WHOLE'],'review pins')
old=root/'day25-expansion/fresh-pilot'; plan=json.load(open(old/'OPENINGS-PLAN.json')); need(sha(old/'OPENINGS-PLAN.json')==declarations['PIN_PLAN'] and sha(old/'produce.py')==declarations['PIN_PRODUCE'],'old pins')
refs={**pins,**plan['known_lists'],**plan['prior_source_hashes']}; extra=a['additional_test_refs']; whole=a['whole_game_u64_refs']
for k,v in {**extra,**whole}.items():need(refs.get(k,v)==v,'overridden pin');refs[k]=v
for sub in ['fresh-pilot','current-wide-v3/real-pilot','current-wide-v3/active-width-lr']:
 d=root/'day25-expansion'/sub
 pp=json.load(open(d/('OPENINGS-PLAN.json' if sub=='fresh-pilot' else 'WIDTH-OPENINGS-PLAN.json')))
 for arm,sh in pp['opening_sha256'].items():
  if arm in ('node-screen','time-confirm'): refs[str((d/f'{arm}-openings.jsonl').relative_to(root))]=sh
 for p in sorted(d.rglob('*.pgn')): need(not p.is_symlink(),'symlink'); refs.setdefault(str(p.relative_to(root)),sha(p))
for p in sorted((root/'day25-expansion/agent01-nnue').rglob('*openings.jsonl')): need(not p.is_symlink(),'symlink');refs[str(p.relative_to(root))]=sha(p)
prev=root/'day25-expansion/agent05-fresh-source-small'; er=json.load(open(prev/'SOURCE-REPORT.json'));need(er['status']=='SOURCE_GATE_BLOCK' and not er['labels_authorized'] and er['counts']=={'train':4000,'validation':1000},'E077 blocked')
efiles=sorted(prev.glob('RAW-*.json'));need(len(efiles)==188,'raw count')
for p in efiles:refs[str(p.relative_to(root))]=sha(p)
prior=set();test=set(); arrays=[];whole_arrays=[];games=0;plies=0;ids=[]
def moves_path(b,moves,test_set=None,prior_set=None,nonstandard=False):
 global games,plies
 games+=1
 if nonstandard and test_set is not None:test_set.add(key(b))
 for i,m in enumerate(moves,start=1):
  if isinstance(m,str): m=chess.Move.from_uci(m)
  need(m in b.legal_moves,'illegal '+m.uci());b.push(m);plies+=1
  if i>=10 or nonstandard:
   k=key(b)
   if prior_set is not None:prior_set.add(k)
   if test_set is not None:test_set.add(k)
def pg_path(pg):
 need(pg is not None and not pg.errors,'PGN invalid');b=pg.board();moves_path(b,pg.mainline_moves(),test_set=test,nonstandard=b.fen()!=chess.STARTING_FEN)
for i,(rel,want) in enumerate(sorted(refs.items())):
 p=root/rel; need(p.is_file() and not p.is_symlink() and sha(p)==want,'pin '+rel)
 if p.suffix=='.u64':
  need(p.stat().st_size%8==0,'unaligned u64'); arr=np.fromfile(p,dtype='<u8');need(arr.size>0,'empty u64')
  if rel in whole or rel in extra:whole_arrays.append(arr)
  if rel in plan['known_lists']:arrays.append(arr)
 elif rel.startswith('day25-expansion/agent05-fresh-source-small/RAW-'):
  raw=json.load(open(p));data=raw['stdout_utf8'].encode(); need(h(data)==raw['raw_stdout_sha256'],'raw stdout');
  for l in data.splitlines():
   q=json.loads(l);ids.append(q['index']);moves_path(chess.Board(),q['moves'],test,prior)
 elif p.suffix=='.jsonl':
  for l in open(p):
   q=json.loads(l)
   if rel in extra:
    need(type(q.get('pgn')) is list and len(q['pgn'])==2,'PGN pair')
    for blob in q['pgn']:
     fd=io.StringIO(blob);pg_path(chess.pgn.read_game(fd));need(chess.pgn.read_game(fd) is None,'extra PGN')
   for k in ('network_symmetry_sha256','canonical_sha256'):
    if k in q:
     prior.add(q[k]);
     if rel in extra:test.add(q[k])
   if 'suffix_keys' in q:test.update(q['suffix_keys'])
   if p.name=='COMPLETE-GAMES.jsonl':moves_path(chess.Board(),q['moves'],prior_set=prior)
 elif p.suffix=='.pgn':
  with open(p) as fd:
   while (pg:=chess.pgn.read_game(fd)) is not None:pg_path(pg)
 elif p.suffix=='.tsv':
  for l in open(p):
   try:k=key(chess.Board(l.split('\t')[0]))
   except ValueError:continue
   prior.add(k)
   if rel in extra:test.add(k)
 if i%20==0:print('refs',i+1,'games',games,'plies',plies,flush=True)
need(ids==list(range(2600250000,2600256000)),'E077 seeds');un=np.unique(np.concatenate(arrays));wu=np.unique(np.concatenate(whole_arrays));need(len(un)==plan['known_digest_union_keys'],'known union')
proof=dict(refs=refs,refreeze_review_sha256=sha(review),prior_keys_sha256=h(canon(sorted(prior))),test_keys_sha256=h(canon(sorted(test))),whole_game_u64_count=len(wu),whole_game_u64_sha256=h(wu.astype('<u8').tobytes()),known_union=len(un),known_union_sha256=h(un.astype('<u8').tobytes()),prior_keys=len(prior),test_keys=len(test),replayed_games=games,replayed_plies=plies,missing=plan['missing'],e075_prospective_materialized=any('agent01-nnue' in k for k in refs),E077_original_gate='BLOCK_RETAINED',E077_exclusion_games=len(ids))
result={'exclusion_proof_sha256':h(canon(proof)),'proof':proof,'independent_key_checks':500,'generation_authorized':False}
output.write_text(json.dumps(result,sort_keys=True)+'\n');print({k:v for k,v in proof.items() if k!='refs'},flush=True)
