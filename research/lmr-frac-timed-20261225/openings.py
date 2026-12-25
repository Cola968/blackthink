import pathlib,sys,hashlib,random,json,numpy as np,chess,chess.pgn,io,csv
P=pathlib.Path(__file__).resolve().parent; B=P.parents[1]; sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
S=B/'gen17-night/day25-crosscloud';hist=B/'kaggle-partial-holdout';sources=[hist/'tierA-positions.u64',hist/'tierB-positions.u64',S/'claude-1114/available-claude-union-v4.u64',S/'claude-0932/realized40k-ordered.u64'];hashes=[hashlib.file_digest(p.open('rb'),'sha256').hexdigest() for p in sources];assert hashes==['aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd','0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8','89c3218445ff398a526dcb8aa38709cfde90a5edb4225bc40ac8f3cc36e3f48f','c87cb585d5ca93acaebe221c995f0b4c292b60f70dac19adf92420da5ae4b273'];union=np.unique(np.concatenate([np.fromfile(p,'<u8') for p in sources]));static=set((B/'gen17-night/static-tech-fresh-20261225/full-path-keys.txt').read_text().splitlines())
# Standard opening families, select only natural development on fourth move. No engine score, no selection by candidate.
families=['e4 e5 Nf3 Nc6 Bb5 a6','e4 e5 Nf3 Nc6 Bc4 Bc5','e4 c5 Nf3 d6 d4 cxd4','e4 c5 Nf3 Nc6 d4 cxd4','e4 e6 d4 d5 Nc3 Nf6','e4 c6 d4 d5 Nc3 dxe4','d4 d5 c4 e6 Nc3 Nf6','d4 Nf6 c4 e6 Nc3 Bb4','d4 Nf6 c4 g6 Nc3 Bg7','d4 d5 Nf3 Nf6 c4 c6','c4 e5 Nc3 Nf6 g3 d5','Nf3 d5 g3 Nf6 Bg2 g6','e4 d6 d4 Nf6 Nc3 g6','d4 Nf6 Nf3 g6 c4 Bg7','e4 e5 Nf3 Nf6 d4 exd4','c4 c5 Nc3 Nc6 Nf3 Nf6','d4 d5 Bf4 Nf6 e3 e6']
families += ['e4 e5 Nf3 Nc6 d4 exd4', 'e4 e5 Nc3 Nf6 f4 d5', 'e4 e5 f4 exf4 Nf3 g5', 'e4 c5 Nf3 e6 d4 cxd4', 'e4 c5 Nf3 g6 d4 cxd4', 'e4 c5 Nc3 Nc6 g3 g6', 'e4 e6 d4 d5 Nd2 Nf6', 'e4 e6 d4 d5 e5 c5', 'e4 c6 d4 d5 e5 Bf5', 'e4 c6 d4 d5 exd5 cxd5', 'e4 d5 exd5 Qxd5 Nc3 Qa5', 'e4 Nf6 e5 Nd5 d4 d6', 'e4 d6 d4 Nf6 Nc3 e5', 'd4 d5 c4 dxc4 Nf3 Nf6', 'd4 Nf6 c4 e6 g3 d5', 'd4 Nf6 c4 g6 Nc3 d5', 'd4 Nf6 c4 c5 d5 e6', 'd4 f5 c4 Nf6 Nc3 e6', 'c4 c5 Nf3 Nc6 d4 cxd4', 'c4 Nf6 Nc3 e5 Nf3 Nc6', 'Nf3 d5 d4 Nf6 c4 e6', 'd4 d5 Nc3 Nf6 Bf4 c5', 'd4 d5 Nf3 Nf6 Bf4 e6', 'c4 e5 g3 Nc6 Bg2 Nf6', 'e4 e5 Nf3 Nf6 Nxe5 d6', 'e4 c5 Nf3 Nc6 Bb5 g6', 'd4 Nf6 Nf3 e6 c4 b6', 'd4 d5 c4 c6 Nc3 Nf6', 'c4 Nf6 g3 g6 Bg2 Bg7', 'Nf3 Nf6 c4 b6 g3 Bb7']
families += ['e4 e5 Nf3 Nc6 c3 d5','e4 e5 Nf3 Nc6 Bb5 Nf6','e4 c5 Nf3 d6 Bb5 Bd7','e4 c5 Nf3 Nc6 c3 Nf6','e4 e6 d4 d5 exd5 exd5','e4 c6 d4 d5 Nc3 dxe4','e4 d6 d4 Nf6 f3 g6','d4 d5 c4 e6 Nf3 Nf6','d4 d5 c4 c6 Nf3 Nf6','d4 Nf6 c4 e6 Nf3 b6','d4 Nf6 c4 g6 g3 Bg7','d4 Nf6 Nf3 g6 g3 Bg7','c4 e5 Nc3 Nc6 Nf3 Nf6','c4 Nf6 Nc3 d5 cxd5 Nxd5','Nf3 Nf6 g3 g6 Bg2 Bg7','Nf3 d5 c4 e6 d4 Nf6']
families += ['e4 e5 Nf3 Nc6 Bc4 Nf6','e4 e5 Nf3 Nc6 Bb5 d6','e4 e5 Nf3 Nf6 d3 Nc6','e4 c5 Nf3 Nc6 Nc3 e6','e4 c5 Nf3 d6 Nc3 Nf6','e4 e6 d4 d5 Nc3 Bb4','e4 c6 d4 d5 Nd2 dxe4','e4 d6 d4 Nf6 Nc3 Nbd7','d4 Nf6 c4 e6 Nf3 Bb4+','d4 d5 c4 e6 Nc3 c6','d4 Nf6 c4 g6 Nc3 d6','d4 Nf6 c4 c5 d5 b5','d4 d5 Nf3 Nf6 e3 e6','c4 Nf6 Nc3 e6 Nf3 d5','c4 e5 g3 Nc6 Nc3 Nf6','Nf3 d5 g3 c5 Bg2 Nc6']
families += ['e4 e5 Nf3 Nc6 d4 exd4','e4 e5 Nc3 Nc6 Nf3 Nf6','e4 e5 Nf3 Nf6 Nc3 Nc6','e4 c5 Nf3 e6 Nc3 Nc6','e4 c5 Nf3 Nc6 d4 cxd4','e4 c5 Nf3 d6 Bb5+ Nc6','e4 e6 d4 d5 Nd2 c5','e4 c6 d4 d5 Nc3 g6','e4 g6 d4 Bg7 Nc3 d6','d4 Nf6 c4 e6 Nc3 d5','d4 Nf6 c4 g6 Nf3 Bg7','d4 d5 c4 dxc4 e3 Nf6','d4 f5 g3 Nf6 Bg2 g6','c4 Nf6 Nc3 e6 g3 d5','Nf3 Nf6 c4 e6 g3 d5','b3 e5 Bb2 Nc6 e3 Nf6']
prior=set()
for line in (B/'compute-coordinator-20261225/BT-B-002/openings.tsv').read_text().splitlines():
 prior.add(digest(chess.Board(line.split('\t')[0])))
for file in (B/'compute-coordinator-20261225/BT-A-019/raw').glob('gen13off-*.jsonl'):
 for line in file.read_text().splitlines():
  pg=chess.pgn.read_game(io.StringIO(json.loads(line)['pgn'][0])); q=pg.board()
  for i,m in enumerate(pg.mainline_moves()):
   q.push(m)
   if i==7: prior.add(digest(q));break
print("prior panel keys",len(prior),file=sys.stderr)
for l in (B/'day25-expansion/search/openings.tsv').read_text().splitlines(): prior.add(digest(chess.Board(l.split("\t")[0])))
for pp in (B/'day25-expansion/loss-tactical/openings.tsv',B/'day25-expansion/capture-safe/research/openings.tsv',B/'day25-expansion/corr-trend/openings.tsv',B/'day25-expansion/corr-pawn-direct/openings.tsv',B/'day25-expansion/corr-pawn-timed/openings.tsv',B/'day25-expansion/aspiration-gen13/openings.tsv',B/'day25-expansion/probcut-gen13/openings.tsv',B/'day25-expansion/histcheck-gen13/openings.tsv',B/'day25-expansion/rfp-safe-discount/openings.tsv',B/'day25-expansion/improving-fallback-gen13/openings.tsv',B/'day25-expansion/lmr-frac-gen13/openings.tsv'):
 for l in pp.read_text().splitlines():
  prior.add(digest(chess.Board(l.split('\t')[0])))
for q in (B/'bt-feature-audit/aspiration-followup/classical.games.tsv', B/'bt-feature-audit/aspiration-followup/synthetic.games.tsv', B/'bt-feature-audit/aspiration-screen/asp.games.tsv'):
 for rec in csv.DictReader(q.open(),delimiter='\t'):
  if rec.get('opening_fen'):prior.add(digest(chess.Board(rec['opening_fen'])))
r=random.Random(202612251617);seen=set(prior);rows=[];reject=0;counts={}
for fam in families:
 b=chess.Board();pre=[]
 for san in fam.split():m=b.parse_san(san);pre.append(m.uci());b.push(m)
 pool=[]
 for m in sorted(b.legal_moves,key=lambda m:m.uci()):
  # Prefer develop, central pawns, recapture or castling; never check on these final two halfmoves.
  def natural(br,x):
   piece=br.piece_type_at(x.from_square);return not br.gives_check(x) and (br.is_capture(x) or br.is_castling(x) or (piece in (chess.KNIGHT,chess.BISHOP) and chess.square_rank(x.from_square) in (0,7) or piece==chess.PAWN and chess.square_file(x.to_square) in (2,3,4,5)))
  if not natural(b,m):continue
  q=b.copy();q.push(m)
  for n in sorted(q.legal_moves,key=lambda m:m.uci()):
   if not natural(q,n):continue
   z=q.copy();z.push(n);h=digest(z);k=np.uint64(int.from_bytes(bytes.fromhex(h)[:8],'little'));i=np.searchsorted(union,k)
   if h in static or (i<len(union) and union[i]==k) or z.is_game_over():reject+=1;continue
   pool.append((h,z.fen(en_passant='fen'),' '.join(pre+[m.uci(),n.uci()])))
 r.shuffle(pool);count=0
 for h,fen,moves in pool:
  if h in seen:continue
  seen.add(h);rows.append((fen,moves));count+=1
  if count==2 or len(rows)==64:break
 counts[fam]=count
 if len(rows)==64:break
assert len(rows)==64,counts
r.shuffle(rows);target=P/'openings.tsv';target.write_text('\n'.join(f'{f}\t{m}' for f,m in rows)+'\n');print(json.dumps({'pairs':len(rows),'families':counts,'excluded_prior_key_candidates':reject,'opening_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'sources_sha256':hashes},indent=2));
