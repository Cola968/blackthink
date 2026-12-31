"""independent check of bt_gen output with python-chess: check_gen.py DIR ENGINE NET
1 replays every logged game (legal moves, result, end reason, records belong to the game, side to move, result from the mover's view)
2 no written record is in exclude-all.hex; exact duplicates  3 score sign: engine re-search of random records from BTDATA alone"""
import sys,glob,re,random,subprocess,chess,numpy as np
from pathlib import Path
D,exe,net=sys.argv[1:4]; bad=[]; n=rec=0; why={}
for f in glob.glob(D+'/games-*.txt'):
    for l in open(f):
        if not l.endswith('\n'): print('last line cut off at the end of the program, left out:',Path(f).name); continue
        t,fen,mv,res,reason,rs=l.rstrip('\n').split('|'); b=chess.Board(fen); res=int(res); pos={}; n+=1; why[reason]=why.get(reason,0)+1
        if not b.is_valid(): bad.append(('invalid start',fen))
        pos[(b.occupied,int(not b.turn))]=b.copy(stack=False)
        for m in mv.split():
            m=chess.Move.from_uci(m)
            if m not in b.legal_moves: bad.append(('illegal',b.fen(),m.uci())); break
            b.push(m); z=(b.occupied,int(not b.turn))
            if z not in pos or pos[z].is_check(): pos[z]=b.copy(stack=False)
        ok={'mate':b.is_checkmate() and res==(0 if b.turn else 2),'stalemate':b.is_stalemate() and res==1,'fifty':b.halfmove_clock>=100 and res==1,'material':b.is_insufficient_material() and res==1}.get(reason,True)
        if t!='r' and reason=='repetition': ok=res==1 and (b.is_repetition(3) or (int(fen.split()[4])>0 and b.is_repetition(2) and b.halfmove_clock>len(b.move_stack)))   # the log starts after the opening moves: the first occurrence can lie before it
        if not ok: bad.append((reason,res,b.fen()))
        for r in rs.split():
            o,stm,sc,w,*_=r.split(':'); k=(int(o,16),int(stm)); rec+=1
            if k not in pos or (pos[k].is_check() and not _): bad.append(('record',r)); continue
            if int(w)==255: continue   # result unknown
            if int(w)&3!=(res if stm=='0' else 2-res): bad.append(('wdl view',r))
print('games',n,why,'records',rec,'PROBLEMS',len(bad),bad[:5])
A=[]
for f in sorted(glob.glob(D+'/train-*.btd')+glob.glob(D+'/val-*.btd')):
    a=np.fromfile(f,dtype=np.uint8).reshape(-1,32); s=a[:,24:26].copy().view('<i2')[:,0].astype(int); pc=np.unpackbits(a[:,:8],axis=1).sum(1); w=a[:,26].copy(); q=(w>2)&(w<=18)
    if len(a): print(Path(f).name,len(a),'|score|<100 %.2f >600 %.2f'%((abs(s)<100).mean(),(abs(s)>600).mean()),'pieces mean %.1f <=12 %.2f'%(pc.mean(),(pc<=12).mean()),'result unknown %.3f adjudicated %.3f'%((w>18).mean(),q.mean()),*(('wdl',(np.bincount((w[w<=18]&3),minlength=3)/(w<=18).sum()).round(2),'corr %.2f'%np.corrcoef(np.tanh(s[w<=18]/400),(w[w<=18]&3))[0,1]) if (w<=18).sum()>9 else ())); A.append(a)
a=np.concatenate(A)[::20]; k=np.concatenate([a[:,:24],a[:,27:28]],1); keys=[x.tobytes() for x in k]
ex={bytes.fromhex(l.strip()) for l in open(Path(__file__).parent/'exclude-all.hex')}
print('records',len(a),'unique',len(set(keys)),'IN HOLDOUT LIST',sum(x in ex for x in keys))
random.seed(1); I=[i for i in random.sample(range(len(a)),min(1500,len(a)))]
def fen(r):
    b=chess.Board(None); o=int.from_bytes(r[:8].tobytes(),'little')
    for j,sq in enumerate(chess.scan_forward(o)): p=int(r[8+j//2]>>(4*(j%2))&15); b.set_piece_at(sq,chess.Piece(p%6+1,p<6))
    b.turn=bool(r[27]==0); return b.fen()
q=subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True); q.stdin.write(f'setoption name EvalFile value {net}\n'); v=[]
for i in I:
    q.stdin.write(f'ucinewgame\nposition fen {fen(a[i])}\ngo nodes 5000\n'); q.stdin.flush(); cur=None
    for l in q.stdout:
        m=re.search(r'score (cp|mate) (-?\d+)',l)
        if m: cur=int(m[2]) if m[1]=='cp' else 4000*(1 if int(m[2])>0 else -1)
        if l.startswith('bestmove'): break
    v.append(cur)
q.stdin.write('quit\n'); q.stdin.flush()
s=a[I][:,24:26].copy().view('<i2')[:,0].astype(int); v=np.array(v)
for c,t in ((0,'white'),(1,'black')):
    z=a[I][:,27]==c; print(t,'to move',z.sum(),'corr %.3f'%np.corrcoef(np.tanh(s[z]/400),np.tanh(v[z]/400))[0,1],'median |diff|',np.median(abs(s[z]-v[z])),'sign flips',((s[z]*v[z]<0)&(abs(s[z])>60)).sum())
