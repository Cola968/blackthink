#!/usr/bin/env python3
"""JSONL export -> one raw BTDATA1 file, game_index shifted by OFFSET so that chunks stay distinguishable. usage: pool.py EXPORT OUT.btd OFFSET"""
import json, sys
from pathlib import Path
import chess
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nnue_pack  # noqa: E402

export, out, offset = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
rows = 0
with open(str(out) + '.tmp', 'wb') as o:
    for f in sorted(export.glob('*.jsonl')):
        for line in f.open():
            r = json.loads(line)
            if r.get('score_cp') is None:
                continue
            o.write(nnue_pack.pack_board(chess.Board(r['fen']), r['score_cp'], nnue_pack.wdl_of(r['result_stm']), r['game_index'] + offset)); rows += 1
Path(str(out) + '.tmp').rename(out)
print(rows, 'rows')
