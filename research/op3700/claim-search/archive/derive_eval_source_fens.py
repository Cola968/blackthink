import pathlib,json,chess,hashlib
D=pathlib.Path('/tmp/AG03-G3-CLAIM-ARCHIVE-20261230')
base=pathlib.Path('/tmp')
cases=[
 ('start',chess.STARTING_FEN,[]),
 ('middlegame','r2qk2r/ppp2ppp/2npbn2/3Np3/2B1P3/2P2N2/PP3PPP/R1BQ1RK1 w kq - 2 10',[]),
 ('endgame','8/5pk1/6p1/5P2/8/5K2/4R3/7r w - - 0 1',[]),
 ('real-history',chess.STARTING_FEN,['g1f3','g8f6','f3g1','f6g8','g1f3','g8f6','f3g1','f6g8']),
 ('legal-ep','7k/8/8/3pP3/8/8/8/4K3 w - d6 0 1',[]),
 ('pinned-ep','4r2k/8/8/3pP3/8/8/8/4K3 w - d6 0 1',[]),
 ('castle','r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 4 1',[])]
C={n:(f,m)for n,f,m in cases};fens=set();pv_lines=0
def add(b):fens.add(b.fen(en_passant='fen'))
def root(f,h):
 b=chess.Board(f);assert b.is_valid();add(b)
 for u in h:b.push_uci(u);add(b)
 return b
for ver in ('v2','v3'):
 raw=base/f'AG03-G3-CLAIM-20261230-{ver}'/'technical-preflight.json';x=json.loads(raw.read_text())
 for r in x['rows']:
  f,h=C[r['name']];b=root(f,h)
  for line in r['raw']:
   if not line.startswith('info depth ')or ' pv 'not in line:continue
   q=b.copy();pv=line.split(' pv ',1)[1].split()
   for u in pv:q.push_uci(u);add(q)
   pv_lines+=1
  q=b.copy();q.push_uci(r['actual']['played']);add(q)
# All literal fixture FENs and observed forced root children; direct fixture does
# not emit internal PVs, so this is not a full visited-search-state list.
fixtures=[('7k/8/8/8/8/8/R7/K7 b - - 99 1','h8g8'),('7k/8/8/8/8/8/R3P3/K7 b - - 99 1','h8g8'),('7k/8/8/8/8/8/R7/K7 w - - 99 1','a2a3'),('7k/8/8/8/8/8/R7/K7 b - - 149 1','h8g8'),('7k/5Q2/6K1/8/8/8/8/8 w - - 149 1','f7g7'),('7k/5Q2/6K1/8/8/8/8/8 w - - 99 1','f7g7'),('7k/8/8/8/8/8/R7/K7 w - - 100 1',None),('7k/8/8/8/8/8/R7/K7 w - - 149 1',None),('7k/8/8/8/8/8/R7/K7 w - - 150 1',None),('7k/6Q1/6K1/8/8/8/8/8 b - - 150 1',None),('8/8/8/8/8/1b6/2k4P/K7 w - - 99 1',None)]
for f,m in fixtures:
 b=root(f,[])
 if m:b.push_uci(m);add(b)
b=root(chess.STARTING_FEN,['g1f3','g8f6','f3g1','f6g8']*4)
q=b.copy();q.push_uci('e2e4');add(q)
f=D/'EVAL-source-fens.txt';f.write_text('\n'.join(sorted(fens))+'\n')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
print('raw UCI PV lines',pv_lines,'unique full FENs',len(fens),'SHA',sha(f))
