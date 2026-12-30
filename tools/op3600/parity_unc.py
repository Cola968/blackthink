"""expected error: engine against PyTorch. parity_unc.py engine.exe ckpt net.bnn unc.pt"""
import re,subprocess,sys,numpy as np,torch,chess,torch.nn.functional as F
import train_a4 as A
E,ck,net,un=sys.argv[1:]; torch.set_num_threads(2); r=np.fromfile('pack-g3/v00.btd',np.uint8).reshape(-1,32); r=np.concatenate([r[::len(r)//200][:200],np.fromfile('pack-g3/v03.btd',np.uint8).reshape(-1,32)[::997][:200]]); x=torch.from_numpy(r.copy())
c=torch.load(ck,map_location='cpu',weights_only=True); n=A.Net(c['hidden']); n.load_state_dict(c['model']); k={}; e0=torch.einsum
def spy(q,a,w): k['a']=a; return e0(q,a,w)
torch.einsum=spy
with torch.no_grad(): *f,_,_=A.decode(x); n(*f); w,b=torch.load(un,weights_only=True)['heads']['lin']; p=(F.softplus((k['a']*w[f[3]]).sum(1)+b[f[3]])*30).clamp(10,150).numpy()
fen=[]
for z in r:
    sq=np.flatnonzero(np.unpackbits(z[:8],bitorder='little')); B=chess.Board(None)
    for i,s in enumerate(sq): v=z[8+i//2]; v=int(v>>4 if i&1 else v&15); B.set_piece_at(int(s),chess.Piece(v%6+1,v<6))
    B.turn=z[27]==0; fen.append(B.fen())
t=subprocess.run([E],input=f'setoption name EvalFile value {net}\n'+''.join(f'position fen {q}\neval\n' for q in fen)+'quit\n',capture_output=True,text=True).stdout; g=np.array([int(v) for v in re.findall(r'expected error (-?\d+)',t)]); assert len(g)==len(p),(len(g),len(p),t[-300:])
print(len(g),'positions, max difference %.2f, mean %.2f, range %d-%d'%(abs(g-p).max(),abs(g-p).mean(),g.min(),g.max()))
