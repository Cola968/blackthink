import os,sys,json,re,threading,random
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent))
from anchor_match import UCI
import chess
files=[P/'games.jsonl']
games={g['id']:g for f in files if f.exists() for l in f.read_text().splitlines() if l.strip() for g in [json.loads(l)] if g['score'] is not None}
mode=sys.argv[1]
budget={'screen':10000,'confirm':500000,'deep':2000000}[mode]
def val(s):return s[1] if s[0]=='cp' else 10000 if s[1]>0 else -10000
def drop(r):return max(0,val(r['best_score'])-val(r['played_score']))
rows=[]
if mode=='screen':
 for g in games.values():
  b=chess.Board()
  for i,s in enumerate(g['moves']):
   m=chess.Move.from_uci(s)
   if i>=8 and ('white' if b.turn else 'black')==g['candidate_color']:
    rows.append(dict(id=g['id'],arm=g['arm'],opponent=g['opponent'],opening=g['opening'],ply=i+1,fen=b.fen(),move=s,san=b.san(m),forced=b.legal_moves.count()==1))
   b.push(m)
else:
 prev='screen' if mode=='confirm' else 'confirm'
 for l in (P/f'audit-{prev}.jsonl').read_text().splitlines():
  r=json.loads(l)
  if r.get('error'):continue
  if not r['forced'] and (drop(r)>=100 if mode=='confirm' else drop(r)>=150 and val(r['best_score'])>-350 and val(r['played_score'])<350):
   rows.append({k:r[k] for k in ('id','arm','opponent','opening','ply','fen','move','san','forced')})
lock=threading.Lock()
cores=sorted(os.sched_getaffinity(0))
score_re=re.compile(r'\bscore (cp|mate) (-?\d+)')
def run(e,h,move=None):
 e.send('ucinewgame');e.send('isready');e.until('readyok',10)
 e.send('position startpos moves '+' '.join(h))
 e.send(f'go nodes {budget}'+(' searchmoves '+move if move else ''))
 lines=e.until('bestmove',30)
 infos=[l for l in lines if l.startswith('info depth ') and score_re.search(l)]
 if not infos:raise RuntimeError(lines[-4:])
 s=score_re.search(infos[-1]);return lines[-1].split()[1],(s[1],int(s[2]))
def emit(r):
 with lock:print(json.dumps(r),flush=True)
def work(index,batch):
 os.sched_setaffinity(0,{cores[index]})
 e=UCI(P.parent/'sf11/src/stockfish',{'Threads':1,'Hash':32})
 try:
  for r in batch:
   try:
    if r['forced']:
     emit({**r,'best_move':r['move'],'best_score':['cp',0],'played_score':['cp',0],'nodes_budget':budget});continue
    h=games[r['id']]['moves'][:r['ply']-1];bm,bs=run(e,h)
    if bm==r['move']:ps=bs
    else:
     pm,ps=run(e,h,r['move'])
     if pm!=r['move']:raise RuntimeError((pm,r['move']))
    emit({**r,'best_move':bm,'best_score':bs,'played_score':ps,'nodes_budget':budget})
   except Exception as x:
    emit({**r,'error':str(x),'nodes_budget':budget})
 finally:e.close()
random.Random(1).shuffle(rows)
resume=os.environ.get('AUDIT_RESUME')
if resume and Path(resume).exists():
 done={(r['id'],r['ply']) for l in Path(resume).read_text().splitlines() if l for r in [json.loads(l)] if not r.get('error')}
 rows=[r for r in rows if (r['id'],r['ply']) not in done]
if os.environ.get('AUDIT_LIMIT'):rows=rows[:int(os.environ['AUDIT_LIMIT'])]
print(f'{mode}: {len(rows)} positions on {len(cores)} cores',file=sys.stderr,flush=True)
with ThreadPoolExecutor(max_workers=len(cores)) as ex:list(ex.map(lambda i:work(i,rows[i::len(cores)]),range(len(cores))))
