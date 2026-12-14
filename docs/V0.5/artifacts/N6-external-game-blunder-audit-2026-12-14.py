import os,sys,json,glob,subprocess,re,time,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import chess
here=Path(__file__).resolve().parent
engine=here/'sf11/src/stockfish'
score_re=re.compile(r'\bscore (cp|mate) (-?\d+)')
def value(score):
    return score[1] if score[0]=='cp' else (10000 if score[1]>0 else -10000)
def drop(r): return max(0,value(r['best_score'])-value(r['played_score']))
class UCI:
    def __init__(self):
        self.p=subprocess.Popen([str(engine)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
        self.send('uci');self.until('uciok')
        self.send('setoption name Threads value 1')
        self.send('setoption name Hash value 32')
        self.send('isready');self.until('readyok')
    def send(self,s): self.p.stdin.write(s+'\n'); self.p.stdin.flush()
    def until(self,t):
        out=[]
        for line in self.p.stdout:
            line=line.strip();out.append(line)
            if line.startswith(t): return out
        raise RuntimeError((t,out))
    def run(self,history,budget,move=None):
        self.send('ucinewgame');self.send('isready');self.until('readyok')
        self.send('position startpos moves '+' '.join(history))
        self.send(f'go nodes {budget}'+(' searchmoves '+move if move else ''))
        lines=self.until('bestmove')
        infos=[l for l in lines if l.startswith('info depth ') and score_re.search(l)]
        if not infos: raise RuntimeError(lines)
        s=score_re.search(infos[-1]);return lines[-1].split()[1],(s[1],int(s[2])),infos[-1]
    def close(self): self.send('quit');self.p.wait(10)
files=['anchor-10plus01.jsonl','anchor-stash-10plus01.jsonl','anchor-weiss10-10plus01.jsonl']
games=[json.loads(line) for fname in files for line in open(here/fname)]
def read_records(p):
    s=p.read_text();d=json.JSONDecoder();j=0
    while j<len(s):
        while j<len(s) and s[j].isspace():j+=1
        if j==len(s):break
        row,j=d.raw_decode(s,j);yield row
lock=threading.Lock()
def emit(row):
    with lock: print(json.dumps(row),flush=True)
mode=sys.argv[1]
budget=int(sys.argv[2])
rows=[]
if mode=='screen':
    for gi,g in enumerate(games):
        b=chess.Board()
        for i,m in enumerate(g['moves']):
            side='white' if b.turn else 'black'
            if i>=8:
                rows.append(dict(game=gi,ply=i+1,candidate=side==g['candidate_color'],opponent=g['opponent'],opening=g['opening'],color=side,fen=b.fen(),san=b.san(chess.Move.from_uci(m)),forced=b.legal_moves.count()==1,move=m))
            b.push_uci(m)
else:
    for r in read_records(here/('game-blunder-confirm.jsonl' if mode=='deep' else 'game-blunder-screen.jsonl')):
        if not r['forced'] and (drop(r)>=150 and value(r['best_score'])>-350 and value(r['played_score'])<350 if mode=='deep' else drop(r)>=100):
            rows.append({k:r[k] for k in ('game','ply','candidate','opponent','opening','color','fen','san','forced','move')})
def work(batch):
    e=UCI()
    try:
        for r in batch:
            if r['forced']:
                emit({**r,'best_move':r['move'],'best_score':['cp',0],'played_score':['cp',0],'nodes_budget':budget});continue
            hist=games[r['game']]['moves'][:r['ply']-1]
            bm,bs,bi=e.run(hist,budget)
            if bm==r['move']: ps,pi=bs,bi
            else:
                pm,ps,pi=e.run(hist,budget,r['move'])
                if pm!=r['move']: raise RuntimeError((pm,r['move']))
            emit({**r,'best_move':bm,'best_score':bs,'played_score':ps,'best_info':bi,'played_info':pi,'nodes_budget':budget})
    finally:e.close()
print(f'{mode}: {len(rows)} positions, {budget} nodes per search',file=sys.stderr,flush=True)
with ThreadPoolExecutor(max_workers=8) as pool: list(pool.map(work,[rows[i::8] for i in range(8)]))
