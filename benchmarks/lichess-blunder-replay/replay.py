#!/usr/bin/env python3
"""Replay adjudicated public positions; diagnostic, never a strength gate."""
import argparse
import hashlib
import json
from pathlib import Path
import chess
import chess.engine


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine', required=True, type=Path)
    p.add_argument('--eval-file', type=Path, help='NNUE path; load must be independently verified in UCI logs')
    p.add_argument('--nodes', type=int, default=200000)
    p.add_argument('--positions', type=Path, default=Path(__file__).with_name('positions.json'))
    p.add_argument('--out', type=Path)
    args = p.parse_args()
    if args.nodes <= 0:
        p.error('--nodes must be positive')
    engine = args.engine.resolve(strict=True)
    net = args.eval_file.resolve(strict=True) if args.eval_file else None
    fixture = json.loads(args.positions.read_text())
    records = []
    with chess.engine.SimpleEngine.popen_uci(str(engine)) as process:
        if 'Hash' in process.options:
            process.configure({'Hash': 64})
        if 'Threads' in process.options:
            process.configure({'Threads': 1})
        if net:
            if 'EvalFile' not in process.options:
                raise RuntimeError('Engine does not advertise EvalFile')
            process.configure({'EvalFile': str(net)})
        for item in fixture['positions']:
            b = chess.Board(item['fen'])
            bad = chess.Move.from_uci(item['played'])
            ref = chess.Move.from_uci(item['reference'])
            if not (b.is_valid() and bad in b.legal_moves and ref in b.legal_moves and bad != ref):
                raise ValueError(f"Invalid fixture: {item['id']}")
            info = process.analyse(b, chess.engine.Limit(nodes=args.nodes), game=object())
            move = info['pv'][0]
            records.append(dict(id=item['id'], choice=move.uci(), bad_repeated=move==bad,
                                reference_matched=move==ref, depth=info.get('depth'), nodes=info.get('nodes'),
                                engine_cp=info['score'].pov(b.turn).score(mate_score=10000), time=info.get('time')))
    result = dict(engine_sha256=hashlib.sha256(engine.read_bytes()).hexdigest(),
                  eval_file_sha256=hashlib.sha256(net.read_bytes()).hexdigest() if net else None,
                  eval_load_verified=False, nodes=args.nodes, records=records,
                  repeated=sum(r['bad_repeated'] for r in records), reference_matches=sum(r['reference_matched'] for r in records),
                  note='Alternative non-reference moves require independent adjudication; no pass/fail or Elo claim.')
    output = json.dumps(result, indent=2)+'\n'
    if args.out:
        args.out.write_text(output)
    print(output, end='')

if __name__ == '__main__':
    main()
