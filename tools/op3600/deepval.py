"""second, better yardstick for checkpoints: loss of A4 nets against the 200k-node labels of the label study (not used in training)
usage: deepval.py ema.pt ..."""
import sys,glob,chess,torch,numpy as np
sys.path[:0]=[r'..\..\..\..\bt-nr\tools','.']
from nnue_pack import pack_board
import train_a4 as T
R=[l.strip().split('|') for f in glob.glob('study/study-*.txt') for l in open(f)]; R=[r for r in R if len(r)==12 and abs(int(r[10]))<2000]
a=b''.join(pack_board(chess.Board(r[1]),int(r[10]),1,0) for r in R); d=torch.from_numpy(np.frombuffer(a,dtype=np.uint8).reshape(-1,32).copy())
fs,fn,off,b,sc,_=T.decode(d); t=torch.sigmoid(sc/400); base=None; rng=np.random.default_rng(1); B=rng.integers(0,len(R),(2000,len(R)))
assert np.array_equal(sc.numpy(),[int(r[10]) for r in R])
for p in sys.argv[1:]:
    c=torch.load(p,map_location='cpu',weights_only=True); n=T.Net(c['hidden']); n.load_state_dict(c['model'])
    with torch.no_grad(): e=((torch.sigmoid(n(fs,fn,off,b).view(-1))-t)**2).numpy()
    if base is None: base=e
    dd=(e-base)[B].mean(1); print(f'{p:34} {e.mean():.6f}  vs first {np.mean(e-base):+.6f} [{np.quantile(dd,.025):+.6f},{np.quantile(dd,.975):+.6f}]',flush=True)
print(len(R),'positions')
