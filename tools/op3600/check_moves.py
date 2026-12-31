"""independent check of the move files (.bmv) with python-chess: check_moves.py DIR [ROWS per file, default 3000]
row count and check byte of ALL rows; for a sample: right side moves, move legal, capture/promotion/check flags true; value files hold only quiet best moves out of check, pol files only the others;
every logged game: the stored best and played move of each row = the move really played in the game; natural results"""
import collections,glob,sys,numpy as np,chess
from pathlib import Path
A=np.dtype([('best','<u2'),('played','<u2'),('depth','u1'),('flags','u1'),('check','u1'),('version','u1')]); D=sys.argv[1]; N=int(sys.argv[2]) if len(sys.argv)>2 else 3000; rng=np.random.default_rng(3); bad=collections.Counter(); ex=[]; tot=collections.Counter()
def fail(k,x): bad[k]+=1; ex.append((k,x)) if len(ex)<6 else None
def board(r,c=''):
    b=chess.Board(None); o=int.from_bytes(r[:8].tobytes(),'little')
    for j,q in enumerate(chess.scan_forward(o)): p=int(r[8+j//2]>>(4*(j%2))&15); b.set_piece_at(q,chess.Piece(p%6+1,p<6))
    b.turn=bool(r[27]==0); return b
def move(v): f=v>>12; return chess.Move(v&63,v>>6&63,[2,3,4,5][f&3] if f>=8 else None),f
for f in sorted(glob.glob(D+'/*.btd')):
    m=Path(f).with_suffix('.bmv')
    if not m.exists(): fail('no move file',f); continue
    r=np.fromfile(f,np.uint8); r=r[:len(r)//32*32].reshape(-1,32); a=np.fromfile(m,np.uint8); a=a[:len(a)//8*8].view(A); n=Path(f).name; k=min(len(r),len(a)); tot[n[:3]]+=k
    if len(r)!=len(a): print('length differs (program stopped?)',n,len(r),len(a))
    if not k: continue
    r,a=r[:k],a[:k]; c=(0x5A+r[:,27]).astype(np.uint8)
    for i in range(24): c=(c.astype(np.uint16)*31+r[:,i]).astype(np.uint8)
    if (c!=a['check']).any() or (a['version']!=1).any(): fail('check byte or version',(n,int((c!=a['check']).sum())))
    if ((a['played']!=0)&(a['best']!=0)&(a['played']!=a['best'])).any(): fail('played differs from best',n)      # today the game always plays the best move
    if '-t-' in n and (a['played']!=0).any(): fail('search row with a played move',n)
    g=a['flags']; w=r[:,26]
    if ((g&16>0)&((w==33)|(w>18)|((w>=16)&(w<=18))|(g&32>0))).any(): fail('flag 16 without a natural result',n)
    if ((g&64>0)&(w>=16)&(w<=18)).any(): fail('adjudicated game in the full sample',n)
    for i in rng.permutation(k)[:N]:
        b=board(r[i]); v=int(a['best'][i]) or int(a['played'][i]); z,fl=move(v); g=int(a['flags'][i]); u=(n,b.fen(),z.uci(),fl)
        if fl in (2,3): b.castling_rights=chess.BB_SQUARES[(chess.H1 if fl==2 else chess.A1) ^ (0 if b.turn else 56)]
        if fl==5: b.ep_square=z.to_square
        if z not in b.legal_moves: fail('illegal move',u); continue
        cap=b.is_capture(z); tot['sample']+=1
        if bool(g&2)!=cap or bool(g&4)!=(z.promotion is not None) or bool(g&1)!=b.is_check(): fail('flag wrong',u+(g,))
        if (cap or z.promotion is not None or b.is_check())!=n.startswith('p'): fail('row in the wrong file',u)
why=collections.Counter(); full=collections.Counter()
for f in glob.glob(D+'/games-*.txt'):
    for l in open(f):
        if not l.endswith('\n'): continue
        t,fen,mv,res,reason,rs=l.rstrip('\n').split('|'); b=chess.Board(fen); P={}; M=mv.split(); why[reason]+=1
        for x in M: P.setdefault((b.occupied,int(not b.turn)),set()).add(x); b.push_uci(x)
        P={k:v for k,v in P.items()}
        for y in rs.split():
            o,s,_,w,be,pl,g=y.split(':'); tot['log rows']+=1; last=(int(o,16),int(s))==(b.occupied,int(not b.turn)); tot['unplayed last move']+=pl=='0'
            if bool(int(g)&16)!=(reason in('mate','stalemate','material') and t!='w'): fail('flag 16 against the end of the game',(reason,g))
            if pl=='0':
                if not (last and reason.startswith('adjudicated')): fail('played 0 inside the game',(reason,y))
            elif move(int(be))[0].uci() not in P.get((int(o,16),int(s)),()): fail('not the move of the game',(b.fen(),y))
            if (reason in('repetition','fifty'))!=(w=='33') and w!='255': fail('claim draw code',(reason,w))
print(dict(tot),'games logged',dict(why)); print('PROBLEMS',dict(bad),ex); sys.exit(bool(bad))
