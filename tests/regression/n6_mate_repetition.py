"""Reproduce the N6 history-dependent false mate; run with engine path and H512 net.
Exit 1 for the affected engine; candidate passes only the focused regression.
"""
import argparse,subprocess
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('engine',type=Path);p.add_argument('net',type=Path)
a=p.parse_args()
proc=subprocess.Popen([str(a.engine.resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
def send(x):proc.stdin.write(x+'\n');proc.stdin.flush()
def until(x):
 lines=[]
 for l in proc.stdout:
  l=l.strip();lines.append(l)
  if l.startswith(x):return lines
 raise RuntimeError(lines)
def search(pos,go):
 send(pos);send(go);lines=until('bestmove')
 assert not any('illegal' in l or 'invalid position' in l for l in lines),lines  # an ignored illegal move would silently change the tested history
 for l in lines:print(l)
 return lines
try:
 send('uci');until('uciok')
 for k,v in {'Threads':1,'Hash':64,'Move Overhead':20,'EvalFile':str(a.net.resolve()),'HistGravity':1,'Futility':1,'SEEPrune':1,'TM07':1,'ThreatOrdering':1,'ThreatLMR':1,'NodeTM':0}.items():send(f'setoption name {k} value {v}')
 send('isready');ready=until('readyok');assert any('EvalFile loaded' in l for l in ready),ready
 send('ucinewgame');send('isready');until('readyok')
 # Same position, but no earlier repetitions in FEN. Warm the TT with a mate score.
 search('position fen 8/8/8/3q4/7P/k1r2P2/4RK2/2q5 w - - 10 63','go depth 4')
 # The earlier rook/queen cycle makes Qc1 a draw; Qxf3+ is a genuine mate in 3.
 result=search('position fen 8/8/8/3q4/4R2P/k1r2P2/5K2/2q5 b - - 3 59 moves c1b2 e4e2 b2c1 e2e4 c1b2 e4e2','go wtime 501 btime 2022 winc 100 binc 100')
 assert result[-1].split()[1]=='d5f3',result[-2:]
 assert any('score mate 3 ' in l for l in result),result
 print('PASS: cached path-dependent mate did not replace genuine mate in three')
finally:
 send('quit');proc.wait(timeout=10)
