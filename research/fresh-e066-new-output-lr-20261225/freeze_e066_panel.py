"""Fresh separate A3 width-only test panel pre-registration, no protected tests or games run."""
from pathlib import Path
import collections,json,hashlib,random,ast,sys,numpy as np,chess,chess.pgn
P=Path(__file__).resolve().parent;B=P.parents[2];F=B/'day25-expansion/fresh-pilot'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
C=P.parent/'real-pilot'
prior_path=C/'PRIOR-KEYS-LOCAL.txt';assert sha(prior_path)==json.load((C/'WIDTH-OPENINGS-PLAN.json').open())['local_prior_sha256'];prior=set(prior_path.read_text().splitlines())
played={}
for f in sorted((C/'RESEARCH-ONLY-E062-SCREEN').glob('seed*/ACTUAL.pgn')):
 played[str(f.relative_to(B))]=sha(f)
 with f.open()as h:
  while True:
   pg=chess.pgn.read_game(h)
   if pg is None:break
   assert not pg.errors;b=pg.board()
   for i,m in enumerate(pg.mainline_moves()):
    assert b.is_legal(m);b.push(m)
    if i+1>=10:prior.add(digest(b))
assert len(played)==4
for f in (C/'node-screen-openings.jsonl',C/'time-confirm-openings.jsonl'):
 played[str(f.relative_to(B))]=sha(f)
 for r in map(json.loads,f.open()):prior.update(r['suffix_keys'])
for q in map(json.loads,(F/'MATCHED-ROWS.jsonl').open()):prior.add(q['canonical_sha256'])
known=json.load((F/'OPENINGS-PLAN.json').open())['known_lists'];arr=[]
for f,h in known.items():p=B/f;assert sha(p)==h;arr.append(np.fromfile(p,'<u8'))
union=np.unique(np.concatenate(arr))
def hit(k):
 v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],'little'));i=np.searchsorted(union,v)
 return k in prior or (i<len(union)and union[i]==v)
source=F/'freeze_openings.py';family_src=B/'day25-expansion/cont4-gen13/openings.py';tree=ast.parse(family_src.read_text());families=[]
for n in tree.body:
 if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='families'for t in n.targets):families+=ast.literal_eval(n.value)
 if isinstance(n,ast.AugAssign)and isinstance(n.target,ast.Name)and n.target.id=='families':families+=ast.literal_eval(n.value)
families=list(dict.fromkeys(families));rnd=random.Random(202612251920);seen=set();rows=[];reject=0
def natural(b,m):
 piece=b.piece_type_at(m.from_square)
 return not b.gives_check(m) and (b.is_capture(m)or b.is_castling(m)or piece in(chess.KNIGHT,chess.BISHOP)and chess.square_rank(m.from_square)in(0,7)or piece==chess.PAWN and chess.square_file(m.to_square)in(2,3,4,5))
def candidate(fam):
 global reject
 b=chess.Board();hist=[];keys=[]
 for san in fam.split():
  m=b.parse_san(san);b.push(m);hist.append(m.uci())
 for step in range(12-len(hist)):
  pool=sorted([m for m in b.legal_moves if natural(b,m)],key=lambda x:x.uci())
  if not pool:return None
  m=rnd.choice(pool);b.push(m);hist.append(m.uci())
  if len(hist)>=10:
   k=digest(b)
   if hit(k)or k in seen:reject+=1;return None
   keys.append(k)
 if b.is_game_over()or b.is_check():return None
 assert len(hist)==12 and len(keys)==3 and len(set(keys))==3
 return b,hist,keys
# New 128 fixed paired starts (64 per seed), independent 64 time reserve (32 per seed).
for count,arm in [(128,'node-screen'),(64,'time-confirm')]:
 queue=families.copy();rnd.shuffle(queue);selected=0
 while selected<count:
  progress=0
  for fam in queue:
   if selected>=count:break
   for attempt in range(200):
    cand=candidate(fam)
    if cand is None:continue
    b,hist,ks=cand
    for k in ks:seen.add(k)
    rows.append(dict(panel=arm,index=selected,family=fam,fen=b.fen(en_passant='fen'),moves_uci=hist,suffix_keys=ks,opening_key=ks[-1]));selected+=1;progress+=1;break
  assert progress
assert len(rows)==192 and len(seen)==576
for arm in ('node-screen','time-confirm'):
 f=P/f'{arm}-openings.jsonl';assert not f.exists();f.write_text(''.join(json.dumps(r,separators=(',',':'))+'\n'for r in rows if r['panel']==arm))
local=P/'PRIOR-KEYS-LOCAL.txt';local.write_text(''.join(k+'\n'for k in sorted(prior)))
r=dict(scope='Independent E066 A3 H768 extra-output research only conditional on export effect gate. All E062 paths and frozen starts excluded, plus prior E050/E051/E058 and known; no protected or official claims',node_pairs=128,time_pairs=64,all_suffix_unique=576,known_overlap=0,known_union=len(union),known_lists=known,local_prior_keys=len(prior),local_prior_sha256=sha(local),previous_played_hashes=played,rejected=reject,opening_sha256={arm:sha(P/f'{arm}-openings.jsonl')for arm in ('node-screen','time-confirm')},unknown_historical_overlap=json.load((F/'FRESH-RESEARCH-GATE.json').open())['unknown_historical_overlap'],production_approved=False,champion_approved=False)
(P/'WIDTH-OPENINGS-PLAN.json').write_text(json.dumps(r,indent=2)+'\n');print({k:v for k,v in r.items()if k not in ('known_lists','previous_played_hashes')})
