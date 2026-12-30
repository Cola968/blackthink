"""new test openings for G4, G5 and the external comparison: 8 or 9 uniformly random legal plies, own seed; equal material, not in check, |G3 score at 4,000 nodes| <= 100;
none is in tiers A-D, exclude-all.hex or (canonically) among each other. Written once, never regenerated; exclude-g4.hex = exclude-all.hex plus all four variants of every opening for the data generators"""
import hashlib,json,re,subprocess,sys,chess,numpy as np
from pathlib import Path
from random import Random
D=Path(__file__).resolve().parent; C=D.parent; sys.path[:0]=[str(C/'handover-57'),str(C/'handover-57/trainer')]
import holdout_manifest as H, build_c as B
SEED=2026123004; N={'g4':3000,'g5':3000,'external':600}; assert not (D/'openings-g4.epd').exists(); rng=Random(SEED); key=lambda b:b.board_fen()+(' w' if b.turn else ' b')
def dig(L): x=[H.fen_board(*key(b).split()) for b in L]; return H.canon_digests(np.stack([a for a,_ in x]),np.array([s for _,s in x],np.uint8))
U=np.unique(np.concatenate([np.fromfile(p,'<u8') for p in [*(C/'handover-57/exclusion').glob('tier*-positions.u64'),C/'handover-g4/tierD-positions.u64']]+[B.raw25(np.frombuffer(bytes.fromhex(re.sub(r'\s','',(C/'exclude-all.hex').read_text())),np.uint8).reshape(-1,25))]))
V={1:1,2:3,3:3,4:5,5:9,6:0}; cand=[]
while len(cand)<17000:
    b=chess.Board()
    for _ in range(8+rng.randrange(2)):
        m=list(b.legal_moves)
        if not m: break
        b.push(rng.choice(m))
    if b.is_check() or b.is_game_over() or sum((1 if p.color else -1)*V[p.piece_type] for p in b.piece_map().values()): continue
    cand.append(b)
d=dig(cand); _,first=np.unique(d,return_index=True); ok=np.zeros(len(d),bool); ok[first]=True; hit=np.isin(d,U); ok&=~hit; cand=[b for b,o in zip(cand,ok) if o]; print('candidates',len(d),'duplicates',len(d)-len(first),'protected',int(hit.sum()),'left',len(cand),flush=True)
E=C/'engines/n13/blackthink.exe'; q=subprocess.Popen([str(E)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True); q.stdin.write(f'setoption name EvalFile value {C/"engines/g3-e04.bnn"}\n'); keep=[]; seen=0
for b in cand:
    q.stdin.write(f'ucinewgame\nposition fen {b.fen()}\ngo nodes 4000\n'); q.stdin.flush(); s=None; seen+=1
    for l in q.stdout:
        m=re.search(r'score cp (-?\d+)',l); s=int(m[1]) if m else (9999 if 'score mate' in l else s)
        if l.startswith('bestmove'): break
    if abs(s)<=100: keep.append((b,s))
    if len(keep)==sum(N.values()): break
q.stdin.write('quit\n'); q.stdin.flush(); print('searched',seen,'balanced',len(keep),flush=True); assert len(keep)==sum(N.values())
i=0; m=dict(seed=SEED,rule=__doc__,files={})
for n,k in N.items():
    p=D/f'openings-{n}.epd'; p.write_text('\n'.join(' '.join(b.fen().split()[:4])+f' hmvc {b.halfmove_clock}; fmvn {b.fullmove_number};' for b,_ in keep[i:i+k])+'\n',newline='\n'); m['files'][p.name]=dict(lines=k,sha256=hashlib.sha256(p.read_bytes()).hexdigest()); i+=k
L=[b for b,_ in keep]; t=np.unique(dig(L)).astype('<u8'); assert len(t)==len(L); (D/'tierE-openings.u64').write_bytes(t.tobytes()); m['files']['tierE-openings.u64']=dict(canonical=len(t),sha256=hashlib.sha256((D/'tierE-openings.u64').read_bytes()).hexdigest())
def k25(b): pc=sorted(b.piece_map().items()); o=sum(1<<s for s,_ in pc); n=bytearray(16); [n.__setitem__(j//2,n[j//2]|(p.piece_type-1+(0 if p.color else 6))<<(4*(j%2))) for j,(_,p) in enumerate(pc)]; return (o.to_bytes(8,'little')+bytes(n)+bytes([0 if b.turn else 1])).hex()
X={k25(v) for b in L for v in (b,b.mirror(),b.transform(chess.flip_horizontal),b.mirror().transform(chess.flip_horizontal))}
a=np.frombuffer(bytes.fromhex(''.join(sorted(X))),np.uint8).reshape(-1,25); assert np.array_equal(np.unique(B.raw25(a)),t),'key format'
old=(C/'exclude-all.hex').read_text().rstrip('\n'); (C/'exclude-g4.hex').write_text(old+'\n'+'\n'.join(sorted(X))+'\n',newline='\n'); m['files']['exclude-g4.hex']=dict(lines=old.count('\n')+1+len(X),sha256=hashlib.sha256((C/'exclude-g4.hex').read_bytes()).hexdigest()); (D/'manifest-E.json').write_text(json.dumps(m,indent=1)); print(json.dumps(m['files'],indent=1))
