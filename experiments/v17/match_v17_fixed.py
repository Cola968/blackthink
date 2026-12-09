"""Paired, equal-movetime local comparison; relative Elo only. No engine score adjudication."""
import subprocess,time,json,math,sys,re,os
from pathlib import Path
root=Path(__file__).resolve().parent
class Pipe:
 def __init__(self,path):
  self.p=subprocess.Popen([str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
 def send(self,s):self.p.stdin.write(s+'\n');self.p.stdin.flush()
 def read(self):
  l=self.p.stdout.readline()
  if not l:raise RuntimeError('process exited')
  return l.strip()
 def wait(self,s):
  while True:
   l=self.read()
   if l.startswith('info string EvalFile rejected'):raise RuntimeError(l)
   if l.startswith(s):return l
 def close(self):
  if self.p.poll() is None:self.p.terminate();self.p.wait(timeout=5)
opts={'V9-base':{},'V9-adapt':{'LmrAdapt':1},'V9-corr':{'CorrHist':1},
 'V9-hist':{'HistGravity':1},'V9-cont':{'HistGravity':1,'ContHist':1},
 'V9-rfp':{'RFPImproving':1},'V9-prune':{'HistGravity':1,'HistoryPrune':1},
 'V9-prefetch':{'TTPrefetch':1},'V9-node':{'NodeTM':1}}
paths={v:'v9/blackthink' for v in opts};options=opts
class Engine(Pipe):
 def __init__(self,kind):
  self.kind=kind; super().__init__(root/paths[kind])
  self.send('uci');advertised=set()
  while True:
   l=self.read()
   if l=='uciok':break
   if l.startswith('option name ') and ' type ' in l:advertised.add(l.split(' type ',1)[0][12:])
  requested=set(options.get(kind,{}))|{'Hash','Move Overhead','EvalFile'}
  if requested-advertised:
   self.close();raise RuntimeError('missing UCI options: '+str(sorted(requested-advertised)))
  self.send('setoption name Hash value 16');self.send('setoption name Move Overhead value 0')
  self.send('setoption name EvalFile value '+str(Path(os.getenv('BT_NET',str(root/'N2.bnn'))).resolve()));self.wait('info string EvalFile loaded')
  for opt,value in options.get(kind,{}).items():self.send('setoption name '+opt+' value '+str(value))
  self.send('isready');self.wait('readyok'); self.send('ucinewgame');self.send('isready');self.wait('readyok')
 def move(self,fen,moves,ms):
  self.send('position fen '+fen+(' moves '+' '.join(moves) if moves else ''));self.send('go movetime '+str(ms))
  last='';counts={}
  while True:
   l=self.read()
   if l.startswith('info string history_skips '): counts={'history_skips':int(l.split()[-1])}
   if l.startswith('bestmove'):return l.split()[1],last,counts
   if l.startswith('info depth '):last=l
fens=[
'r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3',
'rnbqkbnr/pp2pppp/2p5/3p4/3PP3/8/PPP2PPP/RNBQKBNR w KQkq - 0 3',
'rnbqkbnr/pp2pppp/8/2pp4/3P4/2P5/PP2PPPP/RNBQKBNR w KQkq - 0 3',
'rnbqkbnr/pppp1ppp/4p3/8/3PP3/8/PPP2PPP/RNBQKBNR b KQkq - 0 2',
'rnbqkb1r/pppppppp/5n2/8/3P4/2P5/PP2PPPP/RNBQKBNR b KQkq - 0 2',
'rnbqkbnr/pp1ppppp/8/2p5/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2',
'rnbqkbnr/pppp1ppp/8/4p3/1P6/8/P1PPPPPP/RNBQKBNR w KQkq - 0 2',
'rnbqkbnr/pppppp1p/6p1/8/3P4/8/PPP1PPPP/RNBQKBNR w KQkq - 0 2',
'rnbqkbnr/ppp1pppp/8/3p4/2P5/8/PP1PPPPP/RNBQKBNR w KQkq - 0 2',
'rnbqkbnr/pppp1ppp/8/4p3/2P5/8/PP1PPPPP/RNBQKBNR w KQkq - 0 2',
'rnbqkb1r/pppppppp/5n2/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 2',
'rnbqkbnr/pppppppp/8/8/5P2/8/PPPPP1PP/RNBQKBNR b KQkq - 0 1']
def run(candidate,baseline,ms,npairs):
 results=[]; tag=f'{candidate}-vs-{baseline}-{ms}ms'
 for i,fen in enumerate(fens[:npairs]):
  for swap in [False,True]:
   # FENs may start with black, so alternate the side assigned to candidate.
   es=[Engine(candidate if not swap else baseline),Engine(baseline if not swap else candidate)]
   white=es[0].kind;black=es[1].kind
   referee=Pipe(root/'referee');moves=[];result='*';reason='ply cap, unadjudicated';timing={candidate:[],baseline:[]};counts_total={}
   try:
    referee.send('fen '+fen);state=referee.read()
    side0=0 if fen.split()[1]=='w' else 1
    for ply in range(240):
     j=(ply+side0)%2; t=time.monotonic();m,info,counts=es[j].move(fen,moves,ms);timing[es[j].kind].append((time.monotonic()-t)*1000)
     for k,v in counts.items():counts_total[k]=counts_total.get(k,0)+v
     referee.send('move '+m);state=referee.read()
     if state=='illegal':raise RuntimeError(f'illegal move {m}, {es[j].kind}, {moves}')
     moves.append(m);result=state.split()[0]
     if result!='*':reason='referee terminal';break
    score=None if result=='*' else (0.5 if result=='1/2-1/2' else float((result=='1-0' and white==candidate) or (result=='0-1' and black==candidate)))
    game={'pair':i,'fen':fen,'white':white,'black':black,'result':result,'candidate_score':score,'reason':reason,'plies':len(moves),'moves':moves,'last_state':state,'timing_ms':timing,'selective_counts':counts_total}
    results.append(game)
    print(tag,i+1,white,black,result,len(moves),flush=True)
    (root/(tag+'.json')).write_text(json.dumps({'candidate':candidate,'baseline':baseline,'movetime_ms':ms,'hash_mb':16,'ply_cap':240,'games':results},indent=2))
   finally:
    for e in es:e.close()
    referee.close()
if __name__=='__main__':
 run(sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]))
