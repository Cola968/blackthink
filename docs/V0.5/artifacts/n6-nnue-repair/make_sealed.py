import sys,csv,json,random,hashlib
sys.path.insert(0,sys.argv[1]);import chess,chess.pgn
from n6_human_pack import game_hash,START
pgn,out_csv,out_hashes,n_first=sys.argv[2],sys.argv[3],sys.argv[4],int(sys.argv[5])
f=open(pgn,encoding='utf-8');games=[]
while True:
    g=chess.pgn.read_game(f)
    if g is None:break
    games.append(g)
tail=games[n_first:];rnd=random.Random(20261215);rows=[];hashes=[]
for g in tail:
    mv=[m.uci() for m in g.mainline_moves()];hashes.append(game_hash(mv))
rnd.shuffle(tail)
for g in tail:
    b=g.board();mv=list(g.mainline_moves())
    if len(mv)<40:continue
    ply=rnd.randrange(20,min(len(mv)-4,100));
    for i,m in enumerate(mv[:ply]):b.push(m)
    if b.is_check() or b.is_game_over():continue
    rows.append({'fen':b.fen(),'ply':ply,'game_sha256':game_hash([m.uci() for m in mv])})
    if len(rows)>=600:break
with open(out_csv,'w',newline='') as o:
    w=csv.DictWriter(o,fieldnames=['fen','ply','game_sha256']);w.writeheader();w.writerows(rows)
# blocked hashes = historical 515 game ids + sealed tail game trajectories
b515=[r['game_sha256'] for r in csv.DictReader(open(sys.argv[6],encoding='utf-8-sig'))]
open(out_hashes,'w').write('\n'.join(sorted(set(b515)|set(hashes)))+'\n')
print('games',len(games),'tail',len(tail),'sealed rows',len(rows),'blocked',len(set(b515)|set(hashes)))
