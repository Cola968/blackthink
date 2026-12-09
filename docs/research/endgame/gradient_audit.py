import chess,chess.syzygy,random,subprocess,pathlib,re,json,statistics,math
root=pathlib.Path('.').resolve(); rng=random.Random(20261210); rows=[]
p=subprocess.Popen([str(root/'v11/blackthink')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
def send(s):p.stdin.write(s+'\n');p.stdin.flush()
def until(s):
 while True:
  ln=p.stdout.readline()
  if not ln:raise RuntimeError('engine exited')
  if s in ln:return ln.strip()
send('uci');until('uciok');send('setoption name EvalFile value '+str(root/'v11/artifacts/n3-verified/n3-best-verified.bnn'));send('isready');until('readyok')
with chess.syzygy.open_tablebase('tb') as tb:
 while len(rows)<120:
  b=chess.Board(None);b.turn=True
  for sq,sym in zip(rng.sample(list(chess.SQUARES),4),['K','Q','k','n']):b.set_piece_at(sq,chess.Piece.from_symbol(sym))
  if not b.is_valid() or b.is_game_over() or tb.probe_wdl(b)!=2:continue
  dtz=tb.probe_dtz(b)
  if dtz<=1:continue
  send('position fen '+b.fen());send('eval');l=until('info string eval ');
  while not re.search(r'eval (-?\d+)',l):l=until('info string eval ')
  cp=int(re.search(r'eval (-?\d+)',l)[1]);k=b.king(False);f=chess.square_file(k);r=chess.square_rank(k);d=min(f,7-f,r,7-r);kd=chess.square_distance(b.king(True),k)
  rows.append(dict(fen=b.fen(),eval=cp,dtz=dtz,edge_distance=d,king_distance=kd))
send('quit');p.wait();pathlib.Path('rule50/gradient.json').write_text(json.dumps(rows,indent=2)+'\n')
def corr(a,b):
 ma=statistics.mean(a);mb=statistics.mean(b);return sum((x-ma)*(y-mb) for x,y in zip(a,b))/math.sqrt(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b))
print('N',len(rows),'eval min/median/max',min(r['eval'] for r in rows),statistics.median(r['eval'] for r in rows),max(r['eval'] for r in rows))
for k in ('dtz','edge_distance','king_distance'):print(k,'Pearson correlation',round(corr([r['eval'] for r in rows],[r[k] for r in rows]),3))
for d in range(4):
 x=[r['eval'] for r in rows if r['edge_distance']==d];print('edge',d,'n',len(x),'mean',round(statistics.mean(x),1))
