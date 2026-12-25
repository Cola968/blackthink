"""Fresh preregistered opening panels for future isolated TRUE20K research. No games/labels/training."""
import ast,collections,hashlib,json,random,sys,io,csv
from pathlib import Path
import numpy as np,chess,chess.pgn
P=Path(__file__).resolve().parent;B=P.parents[1];D=P.parent/'true20k-scale';E=P.parent/'state-replacement-small'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
assert sha(D/'FINAL-AUDIT.json')=='d89a0d081a0d9c324b01d5297e48fa77a980c893fab34f316b62fd2f8af9a26c'
aud=json.load((D/'FINAL-AUDIT.json').open())
known=json.load((E/'SELECTION.json').open())['known_exclusion_lists'];known['gen17-night/day25-crosscloud/claude-0932/realized40k-ordered.u64']='c87cb585d5ca93acaebe221c995f0b4c292b60f70dac19adf92420da5ae4b273'
norm=json.load((P.parent/'normbig-clean-crosscheck/REPORT.json').open())
for i,h in enumerate(norm['digest_part_sha256'],1):known[f'day25-expansion/normbig-clean-crosscheck/d20full-clean-keys.part{i}of3.u64']=h
arr=[]
for f,h in known.items():p=B/f;assert sha(p)==h;arr.append(np.fromfile(p,'<u8'))
union=np.unique(np.concatenate(arr));assert len(union)>13524635
def hit(h):
 v=np.uint64(int.from_bytes(bytes.fromhex(h)[:8],'little'));i=np.searchsorted(union,v);return i<len(union)and union[i]==v
# Explicit known E045 membership AND all prior technical local start/played path lists.
prior=set();prior_files={}
data=[E/'FROZEN.jsonl']+[D/r['part']/'FROZEN.jsonl'for r in aud['parts']]
data+= [B/f for f in json.load((E/'SELECTION.json').open())['prior_technical_receipts']]
data.append(P.parent/'state-aliasing/FROZEN.jsonl')
for f in data:
 prior_files[str(f.relative_to(B))]=sha(f)
 for l in f.open():prior.add(json.loads(l)['network_symmetry_sha256'])
for f in sorted((B/'day25-expansion').glob('**/openings.tsv')):
 prior_files[str(f.relative_to(B))]=sha(f)
 for line in f.open():
  try:b=chess.Board(line.split('\t')[0]);prior.add(digest(b))
  except ValueError:pass # non-FEN header; actual openings below also checked via PGN
# Local technical games, actual played path after ply8, plus explicit start position.
pg_count=0;pg_plies=0
for f in sorted((B/'day25-expansion').glob('**/*.pgn')):
 if f.is_symlink():continue
 prior_files[str(f.relative_to(B))]=sha(f)
 with f.open(errors='strict')as h:
  while True:
   pg=chess.pgn.read_game(h)
   if pg is None:break
   assert not pg.errors,(f,pg.errors)
   b=pg.board();prior.add(digest(b));pg_count+=1
   for i,m in enumerate(pg.mainline_moves()):
    assert b.is_legal(m);b.push(m);prior.add(digest(b));pg_plies+=1
for arm in ('node-screen','time-confirm'):
 f=P.parent/'true20k-pilot-preflight'/f'{arm}-openings.jsonl';prior_files[str(f.relative_to(B))]=sha(f)
 for line in f.open():prior.update(json.loads(line)['suffix_keys'])
source=P.parent/'cont4-gen13/openings.py';tree=ast.parse(source.read_text());families=[]
for n in tree.body:
 if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='families'for t in n.targets):families+=ast.literal_eval(n.value)
 if isinstance(n,ast.AugAssign)and isinstance(n.target,ast.Name)and n.target.id=='families':families+=ast.literal_eval(n.value)
families=list(dict.fromkeys(families));assert len(families)>=40
rnd=random.Random(202612251824);seen=set();rows=[];reject=collections.Counter();famcount=collections.Counter()
# Natural extension after known family: development, central pawn moves, captures, castle; no score or engine selection.
def natural(b,m):
 piece=b.piece_type_at(m.from_square)
 return not b.gives_check(m) and (b.is_capture(m)or b.is_castling(m)or piece in (chess.KNIGHT,chess.BISHOP)and chess.square_rank(m.from_square)in(0,7)or piece==chess.PAWN and chess.square_file(m.to_square)in(2,3,4,5))
def candidate(fam):
 b=chess.Board();hist=[];keys=[]
 for san in fam.split():
  m=b.parse_san(san);b.push(m);hist.append(m.uci())
 for step in range(12-len(hist)):
  pool=sorted([m for m in b.legal_moves if natural(b,m)],key=lambda m:m.uci())
  if not pool:return None
  m=rnd.choice(pool);b.push(m);hist.append(m.uci())
  if len(hist)>=10:
   k=digest(b)
   if hit(k)or k in prior or k in seen:reject['known_or_previous_suffix']+=1;return None
   keys.append(k)
 if b.is_game_over()or b.is_check():reject['terminal_or_check']+=1;return None
 assert len(hist)==12 and len(keys)==3 and len(set(keys))==3
 return b,hist,keys
# Balanced independent assignments, 128 paired-node and 256 paired-time openings; one endpoint and suffix unique globally.
for count,arm in [(128,'node-screen'),(256,'time-confirm')]:
 queue=families.copy();rnd.shuffle(queue);selected=0
 while selected<count:
  progress=0
  for fam in queue:
   if selected>=count:break
   for attempt in range(200):
    cand=candidate(fam)
    if cand is None:continue
    b,hist,ks=cand
    for k in ks:assert k not in seen;seen.add(k)
    rows.append(dict(panel=arm,index=selected,family=fam,fen=b.fen(en_passant='fen'),moves_uci=hist,suffix_keys=ks,opening_key=ks[-1]));famcount[arm+'/'+fam]+=1;selected+=1;progress+=1;break
  assert progress,'no remaining fresh openings'
 assert selected==count
assert len(rows)==384 and len({r['opening_key']for r in rows})==384 and len(seen)==1152
# These generated opening positions are technical study inputs, remain local until explicit result need.
for arm in ('node-screen','time-confirm'):
 f=P/f'{arm}-openings.jsonl';assert not f.exists();f.write_text(''.join(json.dumps(r,separators=(',',':'))+'\n'for r in rows if r['panel']==arm))
r=dict(scope='New-data isolated pilot E050 fresh preregistered opening preparation; no shared E045 panel suffixes; no protected tests. Known-only exclusions, no global or Champion claim.',node_screen_pairs=128,time_confirm_pairs=256,opening_plies=12,checked_suffix_plies=[10,11,12],all_suffix_keys_unique=1152,known_overlap=0,local_prior_games_replayed=pg_count,local_prior_game_plies=pg_plies,local_prior_keys=len(prior),known_digest_union_keys=len(union),known_lists=known,prior_source_hashes=prior_files,family_counts=dict(famcount),rejected=dict(reject),opening_sha256={arm:sha(P/f'{arm}-openings.jsonl')for arm in ('node-screen','time-confirm')},future_test_plan={'node':'128 paired starts, 20000 actual nodes, 64 disjoint per seed, original Gen13 and candidate, 1 thread/hash64 same profile; uncertainty pair bootstrap and family sensitivity','time':'256 independent paired starts, 10+0.1, exclusive CPU batch, same profile, 1 thread/hash64, include censored and timeouts, never claim official Elo','postgame':'legal full path and actual search telemetry; audit every tested suffix from ply10 against available train/dev/technical; any overlap excluded whole pair before inference; raw outcomes retained, disclose missing protected sets'},missing=aud['missing_exclusions'],training_authorized=False,production_training_started=False)
(P/'OPENINGS-PLAN.json').write_text(json.dumps(r,indent=2)+'\n');print({k:v for k,v in r.items()if k not in ('known_lists','prior_source_hashes','family_counts')})
