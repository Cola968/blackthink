"""Export finished board games from one test condition. The official EAS tool, not this script, scores style."""
import json,sys
from pathlib import Path
import chess
for filename in sys.argv[1:]:
    d=json.loads(Path(filename).read_text())
    for g in d['games']:
        if g['reason']!='referee terminal': continue
        b=chess.Board(g['fen'])
        for key,value in [('Event','Blackthink style pilot '+d['mode']+' '+str(d['budget'])),('Site','Local'),('Date','2026.12.09'),('Round',str(g['pair'])),('White',g['white']),('Black',g['black']),('Result',g['result']),('SetUp','1'),('FEN',g['fen'])]:
            print(f'[{key} "{value}"]')
        print()
        moves=[]
        for i,m in enumerate(g['moves']):
            if b.turn==chess.WHITE:moves.append(str(b.fullmove_number)+'.')
            elif i==0:moves.append(str(b.fullmove_number)+'...')
            move=chess.Move.from_uci(m)
            assert move in b.legal_moves
            moves.append(b.san(move));b.push(move)
        print(' '.join(moves+[g['result']]),end='\n\n')
