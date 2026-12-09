"""Reproduce the exact UCI root fixtures, independently adjudicated via python-chess."""
import argparse,collections,json,pathlib
import chess,chess.engine,chess.syzygy

def adjudicate(b):
    outcome=b.outcome(claim_draw=False)
    if outcome:return outcome
    if b.is_fifty_moves():return chess.Outcome(chess.Termination.FIFTY_MOVES,None)
    if b.is_repetition(3):return chess.Outcome(chess.Termination.THREEFOLD_REPETITION,None)
    return None

def rank_move(board, move, tables):
    child=board.copy(stack=True)
    zero=board.is_zeroing(move)
    child.push(move)
    outcome=adjudicate(child)
    if outcome:
        return (0,0) if outcome.winner is None else (2 if outcome.winner==board.turn else -2,1)
    wdl=-tables.probe_wdl(child)
    dtz=tables.probe_dtz(child)
    distance=1 if zero else abs(dtz)+1
    if abs(wdl)==1 or (wdl and child.halfmove_clock+abs(dtz)>100):wdl=0
    return wdl,(-distance if wdl==2 else distance if wdl==-2 else 0)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    for name in ('engine','baseline','net','tables','fixtures'):a.add_argument('--'+name,required=True,type=pathlib.Path)
    args=a.parse_args()
    fixtures=json.loads(args.fixtures.read_text())
    opts={'Threads':1,'Hash':16,'EvalFile':str(args.net.resolve())}
    points=collections.defaultdict(list)
    with chess.syzygy.open_tablebase(str(args.tables.resolve())) as tb:
        for f in fixtures:
            b=chess.Board(f['fen']);strong=f['strong']; game=object()
            with chess.engine.SimpleEngine.popen_uci(str(args.engine.resolve()),timeout=20) as e:
                e.configure(dict(opts,SyzygyPath=str(args.tables.resolve())))
                for _ in range(200):
                    if adjudicate(b):break
                    if b.turn==strong:
                        answer=e.play(b,chess.engine.Limit(nodes=20000),game=game,info=chess.engine.INFO_ALL)
                        assert answer.info.get('tbhits')==1, b.fen()
                        mv=answer.move
                    else:mv=max(b.legal_moves,key=lambda m:(rank_move(b,m,tb),m.uci()))
                    assert mv in b.legal_moves
                    b.push(mv)
            o=adjudicate(b)
            score=None if not o else .5 if o.winner is None else float(o.winner==strong)
            assert score==(.5 if f['typ']=='KQKN-draw' else 1), (f,score,b.fen())
            points[f['typ']].append(score)
    print({k:len(v) for k,v in points.items()})
    fens=[chess.STARTING_FEN]+[f['fen'] for f in fixtures if f['typ']=='original']
    for mode in ('empty','invalid','re-disabled'):
        with chess.engine.SimpleEngine.popen_uci(str(args.baseline.resolve())) as b,chess.engine.SimpleEngine.popen_uci(str(args.engine.resolve())) as c:
            for e in (b,c):e.configure(opts)
            if mode=='invalid':c.configure({'SyzygyPath':str(args.tables.resolve()/'nonexistent')})
            if mode=='re-disabled':
                c.configure({'SyzygyPath':str(args.tables.resolve())});c.configure({'SyzygyPath':'<empty>'})
            for f in fens:
                pos=chess.Board(f);x=b.analyse(pos,chess.engine.Limit(depth=5),game=object());y=c.analyse(pos,chess.engine.Limit(depth=5),game=object())
                for key in ('score','nodes','pv','depth'):assert x[key]==y[key],(mode,f,key,x[key],y[key])
        print(mode,len(fens),'identical score/nodes/PV/depth')

if __name__=='__main__':main()
