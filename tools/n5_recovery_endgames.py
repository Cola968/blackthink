"""Independent, in-memory 5-piece WDL retention check. No position export."""
from n5_recovery_compare import chess, engine, query, work, collections, random
import chess.syzygy
import sys

def outcome(tb,b,move):
    child=b.copy()
    child.push(move)
    if child.is_checkmate():
        return 2
    w=-tb.probe_wdl(child)
    return 0 if abs(w)==1 else w

def fixtures(tb):
    hard='--unique' in sys.argv
    rng=random.Random(5701 if hard else 5700)
    targets=collections.Counter()
    while sum(targets.values()) < 256:
        b=chess.Board(None)
        b.turn=rng.choice(chess.COLORS)
        pieces=rng.choice(['KRPkr','KPPkp','KQPkq','KBPkb','KNPkn','KBNkr','KRBkr','KRNkr'])
        for square,symbol in zip(rng.sample(range(64),5),pieces):
            b.set_piece_at(square,chess.Piece.from_symbol(symbol))
        if rng.randrange(2):
            b=b.mirror()
        if not b.is_valid() or b.legal_moves.count()<2:
            continue
        w=tb.probe_wdl(b)
        if w not in (0,2) or targets[w,b.turn]>=64:
            continue
        if hard:
            if b.legal_moves.count()<5 or (w==2 and tb.probe_dtz(b)<5):
                continue
            safe=0
            for m in b.legal_moves:
                safe+=outcome(tb,b,m)>=w
                if safe>1:
                    break
            if safe!=1:
                continue
        targets[w,b.turn]+=1
        yield b,w

def main():
    with chess.syzygy.open_tablebase(str(work/'syzygy-345')) as tb:
        positions=list(fixtures(tb))
        if len(set(b.fen() for b,w in positions))!=256:
            raise ValueError('duplicate fixture')
        for arm in ('N4b','N5','cont_hist','syzygy'):
            counts=collections.Counter()
            with engine(arm) as issue:
                for b,w in positions:
                    x=query(issue,b.fen(),'movetime 50')
                    after=outcome(tb,b,chess.Move.from_uci(x['move']))
                    counts['hit']+=x['tb']
                    counts['kept_win' if w else 'kept_draw']+=after>=w
                    counts['dropped_to_loss']+=after==-2
            print(arm,dict(counts),flush=True)

if __name__=='__main__':
    main()
