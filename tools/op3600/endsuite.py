#!/usr/bin/env python3
"""Conversion suite: does a configuration win what is won? No adjudication by score, every game is played to mate, draw or 160 attacker moves.
usage: endsuite.py build [N per class] [seed]        -> endsuite.txt (class|fen, attacker to move)
       endsuite.py run CFG [CFG2 ...] [--nodes N] [--per N] [--workers N] [--defender CFG]
Classes: A elementary mates, B technical wins with at most 5 men (both proven by Syzygy: win for the attacker), C large material advantage from book
positions (queen / rook / piece removed; plausible, not proven). Defender: at most 5 men = Syzygy (longest DTZ), otherwise a fixed engine configuration,
the same for every tested configuration. The attacker never sees the tables. Deterministic positions, fixed nodes, so independent of machine load."""
import argparse,json,random,sys,time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import chess,chess.engine,chess.syzygy
C=Path(__file__).resolve().parent; W=C.parents[3]; TB=[W/'syzygy-3-4man',W/'syzygy-345']; SUITE=C/'endsuite.txt'
A=['KQvK','KRvK','KBBvK','KBNvK','KQvKR','KRRvK']; B=['KPvK','KRPvKR','KQvKP','KBPvK','KPPvKP','KRPvKB','KQPvKQ','KRvKP']
def table():
    t=chess.syzygy.open_tablebase(str(TB[1])); t.add_directory(str(TB[0])); return t
def build(n,seed):
    r=random.Random(seed); tb=table(); out=[]
    for c in A+B:
        k=tries=0
        while k<n and tries<200000:
            tries+=1; b=chess.Board(None); w,l=c.split('v'); sq=r.sample(range(64),len(w)+len(l)); col=r.random()<.5; ok=True
            for i,(p,side) in enumerate([(p,col) for p in w]+[(p,not col) for p in l]):
                if p=='P' and chess.square_rank(sq[i]) in (0,7): ok=False
                b.set_piece_at(sq[i],chess.Piece(chess.PIECE_SYMBOLS.index(p.lower()),side))
            b.turn=col
            if not ok or not b.is_valid() or b.is_game_over(): continue
            if tb.probe_wdl(b)!=2 or (abs(tb.probe_dtz(b))<(3 if 'P' in w else 8)): continue      # really won and not over in a move or two
            if any(b.is_capture(m) for m in b.legal_moves): continue
            out.append((('A:' if c in A else 'B:')+c,b.fen())); k+=1
    book=[l.strip() for l in open(W/'books/UHO_Lichess_4852_v1.epd') if l.strip()]
    for name,pt in (('C:queen',5),('C:rook',4),('C:knight',2)):
        k=0
        while k<n:
            f=r.choice(book).split(); b=chess.Board(' '.join(f[:4])+' 0 1'); q=list(b.pieces(pt,not b.turn))
            if not q or b.is_check(): continue
            b.remove_piece_at(r.choice(q)); b.castling_rights=b.clean_castling_rights(); b.ep_square=None
            if b.is_valid() and not any(b.is_capture(m) for m in b.legal_moves): out.append((name,b.fen())); k+=1
    SUITE.write_text('\n'.join('|'.join(x) for x in out)+'\n'); print(len(out),'positions')
def eng(cfg):
    e=json.loads((C/f'cfg/{cfg}.json').read_text()); p=chess.engine.SimpleEngine.popen_uci(e['exe'],creationflags=0x08000000); p.configure({'EvalFile':e['net'],'Hash':16,**e.get('opts',{})}); return p
def job(a):
    cfg,dfd,nodes,items=a; tb=table(); e,d=eng(cfg),eng(dfd); res=[]
    for cl,fen in items:
        b=chess.Board(fen); me=b.turn; g=object(); L=chess.engine.Limit(nodes=nodes); left=None; why='length'
        for n in range(320):
            if b.is_checkmate(): why='win' if b.turn!=me else 'LOST'; break
            if b.is_stalemate(): why='stalemate'; break
            if b.is_insufficient_material(): why='material'; break
            if b.halfmove_clock>=100: why='fifty'; break
            if b.is_repetition(3): why='repetition'; break
            small=chess.popcount(b.occupied)<=5 and not b.castling_rights
            if small:
                w=tb.probe_wdl(b)*(1 if b.turn==me else -1)
                if w<=0 and left is None: left=n; why='win thrown away'; break
            if b.turn==me: m=e.play(b,L,game=g).move
            elif small:
                def val(m):
                    b.push(m); z=tb.probe_dtz(b) if not b.is_checkmate() else -999; w=tb.probe_wdl(b) if not b.is_checkmate() else -2; b.pop(); return (-w,z if w>0 else 0) if w!=2 else (-2,z)
                m=max(b.legal_moves,key=val)
            else: m=d.play(b,L,game=g).move
            b.push(m)
        res.append((cfg,cl,fen,why,(n+1)//2))
    e.quit(); d.quit(); return res
def main():
    if sys.argv[1]=='build': return build(int((sys.argv[2:3] or [40])[0]),int((sys.argv[3:4] or [36001])[0]))
    ap=argparse.ArgumentParser(); ap.add_argument('cfg',nargs='+'); ap.add_argument('--nodes',type=int,default=20000); ap.add_argument('--per',type=int,default=40); ap.add_argument('--workers',type=int,default=1); ap.add_argument('--defender',default='n6avg'); o=ap.parse_args(sys.argv[2:])
    cnt=defaultdict(int); S=[]
    for l in SUITE.read_text().split('\n'):
        if l:
            c,f=l.split('|'); cnt[c]+=1
            if cnt[c]<=o.per: S.append((c,f))
    t=time.time(); jobs=[(c,o.defender,o.nodes,S[i::o.workers]) for c in o.cfg for i in range(o.workers)]
    with ProcessPoolExecutor(o.workers) as x: R=[r for z in x.map(job,jobs) for r in z]
    out=C/'matches'/f'endsuite-{time.strftime("%d%H%M%S")}.txt'; out.write_text('\n'.join('|'.join(map(str,r)) for r in R)); T={}
    for c,cl,_,why,n in R: T.setdefault(cl,{}).setdefault(c,[]).append((why,n))
    print(f'nodes {o.nodes}, defender {o.defender}, {time.time()-t:.0f} s -> {out.name}\n'+'class'.ljust(12)+''.join(c.rjust(34) for c in o.cfg))
    for cl in list(T)+['all']:
        z=''
        for c in o.cfg:
            q=[y for k in T for y in T[k][c]] if cl=='all' else T[cl][c]; w=[n for y,n in q if y=='win']; bad=defaultdict(int)
            for y,_ in q: bad[y]+=y!='win'
            z+=(f'{len(w)}/{len(q)} '+(f'{sum(w)/len(w):.0f}mv ' if w else '')+','.join(f'{k[:9]}{v}' for k,v in bad.items() if v)).rjust(34)
        print(cl.ljust(12)+z)
if __name__=='__main__': main()
