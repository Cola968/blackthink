import sys, json, logging, collections
sys.path.insert(0,'/home/user/bt-nnue/tools')
import nnue_data as nd, chess, chess.engine, random
cfg=json.load(open('/home/user/nnue-data/n1-run2/config.json'))
buf=collections.deque(maxlen=60)
class H(logging.Handler):
    def emit(self,r): buf.append(self.format(r)[:200])
lg=logging.getLogger('chess.engine'); lg.setLevel(logging.DEBUG); lg.addHandler(H())
eng=sys.argv[1]; idx=int(sys.argv[2])
# replicate simulate but log moves on failure
rng=random.Random(nd.game_seed(cfg['seed'],idx)); board=chess.Board(); moves=[]
with chess.engine.SimpleEngine.popen_uci(eng,timeout=30) as e:
    e.configure({"Hash":cfg['hash_mb']}|({"Threads":1} if "Threads" in e.options else {}))
    game=object()
    try:
        while len(moves)<cfg['max_plies'] and not board.is_game_over(claim_draw=True):
            ply=len(moves)
            if ply<cfg['random_plies']:
                m=rng.choice(sorted(board.legal_moves,key=lambda m:m.uci()))
            else:
                m=e.play(board,chess.engine.Limit(nodes=cfg['nodes']),game=game,info=chess.engine.INFO_SCORE).move
            moves.append(m.uci()); board.push(m)
        print("completed",len(moves))
    except Exception as ex:
        print("FAIL ply",len(moves),type(ex).__name__,str(ex)[:100]); print(" ".join(moves[-12:]))
        print("\n".join(buf))
