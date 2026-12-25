import pathlib,json,io,subprocess,chess,chess.pgn
P=pathlib.Path
old=P('day25-expansion/loss/run1')
bdir=next(P('compute-coordinator-20261225/BT-A-018/package/engines').glob('00*')).resolve()
games={g['game_id']:g for g in json.loads((old/'sample.json').read_text())}
rows=[json.loads(r) for r in (old/'deep.jsonl').read_text().splitlines()]
sel=[r for r in rows if (r['game_id'],r['ply']) in [('gen13aff-s2:32:b',27),('gen13off-s2:82:b',25)]]
options=['Threads=1','Hash=64','EvalMode=nnue','PawnHist=1','ContHist=1','CaptHist=1','BadCaptOrder=2','IIR=1','TTEval=2','Razor=1','LmrAdapt=1','LmrHist=1','HistPrune=1','FutLmr=1','Singular=1','NodeTM=0','OwnBook=false','DiagRootTrace=1']
def run(r, cap, extra=(), exe=None):
 game=chess.pgn.read_game(io.StringIO(games[r['game_id']]['pgn'])); b=game.board();moves=list(game.mainline_moves())[:r['ply']]
 for m in moves:b.push(m)
 assert b.fen()==r['fen']
 p=subprocess.Popen([str(exe or bdir/'blackthink')],cwd=bdir,text=True,stdout=subprocess.PIPE,stdin=subprocess.PIPE,bufsize=1)
 def send(s): p.stdin.write(s+'\n');p.stdin.flush()
 def read(stop):
  out=[]
  while True:
   l=p.stdout.readline()
   if not l:raise RuntimeError('EOF')
   out.append(l.strip())
   if l.startswith(stop):return out
 send('uci');read('uciok')
 send('setoption name EvalFile value '+str(bdir/'blackthink.bnn'))
 for s in options+list(extra):send('setoption name '+s.replace('=',' value '))
 send('isready');read('readyok');send('ucinewgame');send('position startpos moves '+' '.join(m.uci() for m in moves));send('go nodes '+str(cap));out=read('bestmove')
 send('quit');assert p.wait(timeout=10)==0
 return out
out=P(__file__).parent
if __name__=='__main__':
 for n,r in enumerate(sel):
  for cap in [5000,10000,20000,80000]:
   for k in (0,1):
    lines=run(r,cap,exe=(out/f'blackthink-{k}').resolve());fn=out/f'{n}-{cap}-mode{k}.log';fn.write_text('\n'.join(lines)+'\n')
    print(n,cap,k,lines[-1],len(lines))
