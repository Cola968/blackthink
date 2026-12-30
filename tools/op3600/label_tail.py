"""gross label errors by kind of row, not correlations: label_tail.py DIR KINDS N NODES   every sampled row searched again with cleared tables at NODES and, where the difference is large, at 8 x NODES (own engine; a reference, not the truth)"""
import glob,re,subprocess,sys,json,numpy as np,chess
from pathlib import Path
C=Path(__file__).resolve().parent; D,K,N,Q=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]); rng=np.random.default_rng(11); e=subprocess.Popen([str(C/'final/candidate-g3-e04/blackthink.exe')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True); say=lambda x:(e.stdin.write(x+'\n'),e.stdin.flush()); say(f"setoption name EvalFile value {(C/'engines/g3-e04.bnn').as_posix()}\nsetoption name Hash value 32")
W=lambda s:1/(1+np.exp(-s/170))
def go(f,n):
    say(f'ucinewgame\nposition fen {f}\ngo nodes {n}'); c=0
    for l in e.stdout:
        if (m:=re.search(r'score (cp|mate) (-?\d+)',l)) and 'bound' not in l: c=int(m[2]) if m[1]=='cp' else (3000 if int(m[2])>0 else -3000)
        if l.startswith('bestmove'): return c
for T in K:
    a=np.concatenate([np.fromfile(f,np.uint8).reshape(-1,32) for f in sorted(glob.glob(f'{D}/train-{T}-*.btd'))]); E=[]; X=[]
    for r in a[rng.permutation(len(a))[:N]]:
        b=chess.Board(None); o=int.from_bytes(r[:8].tobytes(),'little')
        for j,sq in enumerate(chess.scan_forward(o)): p=int(r[8+j//2]>>(4*(j%2))&15); b.set_piece_at(sq,chess.Piece(p%6+1,p<6))
        b.turn=bool(r[27]==0); f=b.fen(); s=int(r[24:26].copy().view('<i2')[0]); d=go(f,Q); x=W(d)-W(s)
        if abs(x)>.15: d2=go(f,8*Q); y=W(d2)-W(s); X.append((f,s,d,d2)); x=y if x*y>0 else 0.
        E.append(abs(x))
    E=np.array(E); n=len(E); print(T,n,'mean error %.4f'%E.mean(),*(f'>{t:g}: {(E>t).sum()} ({100*(E>t).mean():.1f} %)' for t in (.1,.15,.25,.4)),flush=True); json.dump(X,open(f'{D}/tail-{T}.json','w'))
say('quit')
