"""Offline, four-piece endgame regression prototype; not a UCI engine patch.
Only exact fixture family KQvKN, KQvK and KNvK; unknown tables raise rather than guess.
python-chess is an external test dependency. No remote lookup during play.
"""
import argparse
import chess
import chess.pgn
import chess.syzygy

def adjudicate(b):
    o=b.outcome(claim_draw=False)
    if o:return o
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
    # This fixture starts at halfmove clock zero; do not generalize this
    # conservative rule to an unrestricted Syzygy root implementation.
    if abs(wdl)==1 or (wdl and child.halfmove_clock+abs(dtz)>100):
        wdl=0
    return wdl,(-distance if wdl==2 else distance if wdl==-2 else 0)

def select(board,tables):
    return max(board.legal_moves,key=lambda m:(rank_move(board,m,tables),m.uci()))

def run(tables_dir,out):
    b=chess.Board('5Q2/4k1K1/8/8/3n4/8/8/8 b - - 0 70');g=chess.pgn.Game();g.setup(b);g.headers.update({'Event':'Offline Syzygy regression prototype','White':'DTZ policy','Black':'DTZ policy'});node=g
    with chess.syzygy.open_tablebase(tables_dir) as tb:
        assert tb.probe_wdl(b)==-2 and tb.probe_dtz(b)==-30
        for i in range(200):
            if adjudicate(b):break
            m=select(b,tb);node=node.add_variation(m);b.push(m)
        outcome=adjudicate(b);assert outcome and outcome.winner==chess.WHITE,(b.fen(),outcome)
        g.headers['Result']=outcome.result();open(out,'w').write(str(g)+'\n')
        print('PASS:', b.ply()-139,'half-moves; result',outcome.result(),outcome.termination.name)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--tables',required=True);ap.add_argument('--out',required=True);a=ap.parse_args();run(a.tables,a.out)
