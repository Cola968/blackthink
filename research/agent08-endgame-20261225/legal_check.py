#!/usr/bin/env python3
"""Independent legal move set checker on generated synthetic fixtures only."""
import chess,json,sys
samples=json.load(sys.stdin)
assert len(samples)==1024
edges=0
for row in samples:
    b=chess.Board(row["fen"])
    assert b.is_valid(),row["fen"]
    moves=sorted(m.uci() for m in b.legal_moves)
    assert moves==row["moves"],(row["fen"],moves,row["moves"])
    edges+=len(moves)
assert edges==12600
print(json.dumps({"sample_count":len(samples),"legal_edges":edges,"python_chess":chess.__version__}))
