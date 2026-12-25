#!/usr/bin/env python3
"""Replay every PGN against recorded panel, game-state score and termination."""
import pathlib,json,chess,chess.pgn,hashlib,collections
D=pathlib.Path(__file__).parent
rows=[l.split('\t') for l in (D/'openings.tsv').read_text().splitlines()]
state=[json.loads(l) for l in (D/'GAMES.jsonl').read_text().splitlines()]
assert len(rows)==len(set(fen for fen,_ in rows))==32 and len(state)==64
paths=set();plies=0;epds=set();count=0
with (D/'GAMES.pgn').open() as f:
    for s in state:
        game=chess.pgn.read_game(f);assert game and not game.errors
        idx=s['pair'];cw=s['candidate_white'];fen,hist=rows[idx];b=game.board()
        moves=list(game.mainline_moves());assert ' '.join(m.uci() for m in moves[:8])==hist
        for n,m in enumerate(moves):
            assert m in b.legal_moves;b.push(m);plies+=1
            if n==7:assert b.fen(en_passant='fen')==fen;epds.add(b.epd())
        assert len(moves)==s['plies']
        assert game.headers['White']==('candidate' if cw else 'base')
        assert game.headers['Black']==('base' if cw else 'candidate')
        assert game.headers['Result']==s['result']
        outcome=b.outcome(claim_draw=True);result=outcome.result() if outcome else '*';score=None if outcome is None else .5 if outcome.winner is None else float(outcome.winner==cw)
        assert score==s['score'] and result==s['result'] and game.headers['Termination']==s['reason']
        if outcome:assert outcome.termination.name==s['reason']
        else:assert s['reason']=='PLY_CAP' and len(moves)-8==300
        paths.add(tuple(m.uci() for m in moves));count+=1
    assert chess.pgn.read_game(f) is None
assert len(epds)==32
for i in range(32):assert [r['candidate_white'] for r in state if r['pair']==i]==[True,False]
print('PASS: 64 legal PGNs /',plies,'legal plies, 32 unique opening EPDs,',len(paths),'unique full paths; state results, termination, pairing, candidate colors match')
