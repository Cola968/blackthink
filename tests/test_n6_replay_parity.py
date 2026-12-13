#!/usr/bin/env python3
"""Independent python-chess replay + complete ordered BTDATA1 byte parity."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import chess

RECORD = struct.Struct('<Q16shBBI')

def opening(seed, index, length):
    rng = random.Random(int(hashlib.sha256(f'{seed}:game:{index}'.encode()).hexdigest()[:16], 16))
    board = chess.Board(); moves = []
    for _ in range(length):
        if board.is_game_over(claim_draw=True): break
        move = rng.choice(sorted(board.legal_moves, key=lambda m: m.uci()))
        moves.append(move.uci()); board.push(move)
    return moves

def pack(board, cp, winner, index):
    pieces = [0 if not (p := board.piece_at(sq)) else p.piece_type-1 + (0 if p.color else 6)
              for sq in chess.scan_forward(board.occupied)]
    pieces += [0] * (32-len(pieces))
    nib = bytes(pieces[i] | pieces[i+1]<<4 for i in range(0,32,2))
    stm = 0 if board.turn else 1
    return RECORD.pack(board.occupied,nib,cp,1 if winner==-1 else 2 if winner==stm else 0,stm,index)

def expected(game, opening_moves, length, stride, max_plies, coverage):
    board = chess.Board(); samples=game['samples']; moves=game['moves']
    assert moves[:len(opening_moves)] == opening_moves
    assert len(moves)<=max_plies
    assert [s['ply'] for s in samples]==list(range(length,len(moves),stride))
    by_ply={s['ply']:s for s in samples}; candidates=[]
    for ply, uci in enumerate(moves):
        assert not board.is_game_over(claim_draw=True), ('move after terminal',game['index'],ply)
        move=board.parse_uci(uci)
        if board.is_castling(move): coverage['castling']+=1
        if board.is_en_passant(move): coverage['ep']+=1
        if move.promotion: coverage['promotion']+=1
        if ply in by_ply:
            sample=by_ply[ply]; assert sample['bestmove']==uci
            if (not board.is_check() and not board.is_capture(move) and not move.promotion
                and sample['mate'] is None and sample['cp'] is not None and abs(sample['cp'])<=1000):
                candidates.append((board.copy(stack=False), sample['cp']))
        board.push(move)
    outcome=board.outcome(claim_draw=True)
    reason=game['over']; kinds={'checkmate':'CHECKMATE','stalemate':'STALEMATE','insufficient':'INSUFFICIENT_MATERIAL',
        '75':'SEVENTYFIVE_MOVES','50':'FIFTY_MOVES','50claim':'FIFTY_MOVES','threefold':'THREEFOLD_REPETITION','threefold-next':'THREEFOLD_REPETITION'}
    if outcome:
        assert kinds[reason]==outcome.termination.name,(game['index'],reason,outcome)
        winner=-1 if outcome.winner is None else 0 if outcome.winner else 1
    else:
        assert reason=='ply-limit' and len(moves)==max_plies
        winner=-2
    coverage[reason]+=1
    return winner, b''.join(pack(b,cp,winner,game['index']) for b,cp in candidates) if outcome else b''

def run(engine, eval_file, games, nodes, seed):
    coverage=collections.Counter(); totals=collections.Counter()
    def group(jobs,length,max_plies,root):
        stride=3; percent=30
        args=[str(engine),'--nodes',str(nodes),'--fast-nodes',str(nodes),'--random-plies',str(length),'--sample-every',str(stride),'--max-plies',str(max_plies)]
        if eval_file: args+=['--eval-file',str(eval_file)]
        data=''.join(f'{i} '+(' '.join(m) or '-')+'\n' for i,m in jobs)
        ref=[json.loads(line) for line in subprocess.check_output(args,input=data,text=True,timeout=600).splitlines()]
        native=[json.loads(line) for line in subprocess.check_output(args+['--btd-dir',str(root),'--block-games','11','--split-seed',str(seed),'--validation-percent',str(percent)],input=data,text=True,timeout=600).splitlines()]
        assert len(ref)==len(native)==len(jobs)
        want=[bytearray(),bytearray()]; ledger=[]
        for (i,m),g,n in zip(jobs,ref,native):
            assert g['index']==n['index']==i
            winner,rows=expected(g,m,length,stride,max_plies,coverage)
            assert n['winner']==winner and n['rows']==len(rows)//32,(i,n,winner,len(rows))
            split=int(int(hashlib.sha256(f'{seed}:split:{i}'.encode()).hexdigest()[:16],16)%100<percent)
            want[split].extend(rows); ledger.append((i,split,winner,len(rows)//32,g['over']))
        blocks=sorted(root.glob('block-*'),key=lambda b:int(b.name.split('-')[1])); actual=[]
        for b in blocks:
            for row in (b/'games.tsv').read_text().splitlines():
                fields=row.split('\t'); actual.append((*map(int,fields[:4]),fields[4]))
        assert actual==ledger
        for split,label in enumerate(('train','validation')):
            got=b''.join((b/f'{label}.btd').read_bytes() for b in blocks)
            assert got==want[split],(label,len(got),len(want[split]))
            totals[label]+=len(got)//32
        totals['games']+=len(jobs)
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)
        group([(i,opening(seed,i,8)) for i in range(games)],8,300,p/'random')
        # Explicit legal paths for castling, EP, promotion, mate and claim-by-next-move repetition.
        paths=[['e2e4','e7e5','g1f3','b8c6','f1c4','g8f6','e1g1'],
               ['e2e4','a7a6','e4e5','d7d5','e5d6'],
               ['a2a4','h7h5','a4a5','h5h4','a5a6','h4h3','a6b7','h3g2','b7a8q'],
               ['f2f3','e7e5','g2g4','d8h4'],
               ['g1f3','g8f6','f3g1','f6g8','g1f3','g8f6','f3g1']]
        for j,m in enumerate(paths): group([(games+j,m)],len(m),300,p/f'target-{j}')
        group([(games+len(paths),[])],0,1,p/'unfinished')
    result={'status':'PASS','python_chess':chess.__version__,'nodes':nodes,'seed':seed,'counts':dict(totals),'coverage':dict(coverage),
            'engine_sha256':hashlib.sha256(engine.read_bytes()).hexdigest(),
            'net_sha256':hashlib.sha256(eval_file.read_bytes()).hexdigest() if eval_file else None}
    print(json.dumps(result,indent=2)); return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('engine',type=Path); p.add_argument('--eval-file',type=Path)
    p.add_argument('--games',type=int,default=32); p.add_argument('--nodes',type=int,default=150); p.add_argument('--seed',type=int,default=7)
    a=p.parse_args(); run(a.engine.resolve(),a.eval_file.resolve() if a.eval_file else None,a.games,a.nodes,a.seed)
