"""where do the points go: mean loss per own move by kind of position, lost games against the others (analysis only, never training data)"""
import json,collections,random,chess
R=[json.loads(l) for l in open('diag/stage1.jsonl')]; V={chess.KNIGHT:3,chess.BISHOP:3,chess.ROOK:5,chess.QUEEN:9}
def passed(b,c):
    n=0
    for q in b.pieces(chess.PAWN,c):
        f,r=q%8,q//8; ok=True
        for z in b.pieces(chess.PAWN,not c):
            if abs(z%8-f)<=1 and ((z//8>r) if c else (z//8<r)): ok=False;break
        n+=ok
    return n
def kinds(b):
    us=b.turn; npm=sum(V[t]*len(b.pieces(t,c)) for t in V for c in (0,1)); k=['phase: '+('opening/middle >46' if npm>46 else 'middle 27-46' if npm>26 else 'late 13-26' if npm>12 else 'ending <=12')]
    k.append('queens: '+('both' if b.pieces(chess.QUEEN,1) and b.pieces(chess.QUEEN,0) else 'none/one'))
    a,z=b.king(us),b.king(not us); k.append('kings: '+('opposite wings' if (a%8<4)!=(z%8<4) else 'same wing'))
    m=lambda c:sum(V[t]*len(b.pieces(t,c)) for t in V)+len(b.pieces(chess.PAWN,c)); d=m(us)-m(not us); k.append('material: '+('up' if d>0 else 'down' if d<0 else 'equal'))
    k.append('passed: '+('ours' if passed(b,us) else '')+('+theirs' if passed(b,not us) else '')); lock=sum(1 for q in b.pieces(chess.PAWN,1) if b.piece_type_at(q+8)==chess.PAWN and not b.color_at(q+8)); k.append('blocked pawn pairs: '+('0-1' if lock<2 else '2-3' if lock<4 else '4+'))
    ring=sum(len(b.attackers(not us,q)) for q in b.attacks(a)); k.append('attack on our king zone: '+('0-2' if ring<3 else '3-5' if ring<6 else '6+')); return k
A=collections.defaultdict(lambda:[[],[]])
for r in R:
    b=chess.Board(); [b.push_uci(m) for m in r['mv']]; d=min(max(r['drop'],0),300)
    for k in kinds(b)+['all','side: '+('white' if b.turn else 'black')]: A[k][r['res']>0].append((d,r['id'].split('-')[0]))
rng=random.Random(1)
def ci(x):
    g=collections.defaultdict(list); [g[i].append(d) for d,i in x]; g=list(g.values()); s=sorted(sum(map(sum,z))/sum(map(len,z)) for z in ([rng.choice(g) for _ in g] for _ in range(400))) if g else [0]*400; return s[10],s[389]
print('kind | lost games: moves, mean loss [95 %], share of all lost points | other games: moves, mean loss'); T=sum(d for d,_ in A['all'][0])
for k in sorted(A):
    x,y=A[k]; m=lambda z:sum(d for d,_ in z)/max(1,len(z)); print(f'{k:36} {len(x):5} {m(x):5.1f} [{ci(x)[0]:.1f}, {ci(x)[1]:.1f}] {100*sum(d for d,_ in x)/T:4.0f} % | {len(y):5} {m(y):5.1f}')
