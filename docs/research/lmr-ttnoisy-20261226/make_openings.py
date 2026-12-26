import sys,random,chess,chess.engine,numpy as np,glob
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'tools'); import holdout_manifest as hm
# run from the repository root: python3 <this file> <dir with base-build/, gen13.bnn, hold/*.u64> <count>
S=sys.argv[1]; N=int(sys.argv[2])
hold=set()
for f in glob.glob(S+'/hold/*.u64'): hold|=set(np.fromfile(f,'<u8').tolist())
def dig(b):
    a,stm=hm.fen_board(b.board_fen(),'w' if b.turn else 'b')
    return int(hm.canon_digests(a[None],np.array([stm],np.uint8))[0])
rng=random.Random(2026122602); seen=set()
for f in ['docs/research/lmr-cutoffcnt-20261225/openings.txt','docs/research/lmr-cutoffcnt-tc-20261226/openings.txt']:
    for line in open(f):
        if line.startswith('#') or not line.strip(): continue
        b0=chess.Board()
        for u in line.split(): b0.push_uci(u)
        seen.add(dig(b0))
used=len(seen); cand=[]; excluded=0
while len(cand)<N*4:
    b=chess.Board()
    for _ in range(8):
        m=list(b.legal_moves)
        if not m: break
        b.push(rng.choice(m))
    if len(b.move_stack)<8 or b.is_game_over(): continue
    ds=[]; r=chess.Board()
    for m in b.move_stack: r.push(m); ds.append(dig(r))
    if ds[-1] in hold: excluded+=1; continue
    if ds[-1] in seen: continue
    seen.add(ds[-1]); cand.append(b)
es=[chess.engine.SimpleEngine.popen_uci(S+'/base-build/blackthink') for _ in range(4)]
for e in es: e.configure({"EvalFile":S+'/gen13.bnn'})
def work(k):
    out={}
    for i in range(k,len(cand),4):
        info=es[k].analyse(cand[i],chess.engine.Limit(nodes=10000),game=i)
        out[i]=info['score'].relative.score(mate_score=10000)
    return out
res={}
with ThreadPoolExecutor(4) as ex:
    for o in ex.map(work,range(4)): res.update(o)
for e in es: e.quit()
keep=[cand[i] for i in range(len(cand)) if abs(res[i])<=80][:N]
print(len(cand),'candidates,',used,'earlier end positions blocked,',excluded,'holdout end positions excluded,',len(keep),'kept',file=sys.stderr)
print('# random 8 plies seed 2026122602, |Gen13 10k-node score| <= 80, distinct canonical end positions, holdout digests and earlier screen/TC openings excluded')
for b in keep: print(' '.join(m.uci() for m in b.move_stack))
