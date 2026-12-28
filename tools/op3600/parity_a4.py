"""engine evaluation of a BTN4 file against the PyTorch model on random game positions: parity_a4.py engine ema.pt net.bnn"""
import sys,random,chess,subprocess,re,torch,numpy as np
sys.path[:0]=[r'..\..\..\..\bt-nr\tools','.']
from nnue_pack import pack_board
import train_a4 as T
c=torch.load(sys.argv[2],map_location='cpu',weights_only=True); n=T.Net(c['hidden']); n.load_state_dict(c['model'])
random.seed(5); B=[]
while len(B)<400:
    b=chess.Board()
    for _ in range(random.randrange(4,140)):
        m=list(b.legal_moves)
        if not m: break
        b.push(random.choice(m))
    if b.is_valid(): B.append(b.copy(stack=False))
r=torch.from_numpy(np.frombuffer(b''.join(pack_board(b,0,1,0) for b in B),dtype=np.uint8).reshape(-1,32).copy())
fs,fn,off,bk,_,_=T.decode(r)
with torch.no_grad(): py=(n(fs,fn,off,bk)*400).numpy()
out=subprocess.run([sys.argv[1]],input=f'setoption name EvalFile value {sys.argv[3]}\n'+''.join(f'position fen {b.fen()}\neval\n' for b in B)+'quit\n',capture_output=True,text=True).stdout
en=np.array([int(x) for x in re.findall(r'info string eval (-?\d+) \(side',out)]); d=np.abs(en-py)
print(len(en),'loaded' in out,'mean |eval|',np.abs(py).mean().round(1),'mean diff',d.mean().round(2),'max',d.max().round(1))
