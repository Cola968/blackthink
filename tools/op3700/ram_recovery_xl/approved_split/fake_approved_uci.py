#!/usr/bin/env python3
"""Synthetic test fixture only, NOT an engine."""
import os,sys,chess,json
mpv=1;b=chess.Board()
for l in sys.stdin:
 l=l.strip()
 if l=='uci':
  print('id name synthetic')
  pass # deliberately no MultiPV
  print('uciok',flush=True)
 elif l.startswith('setoption name MultiPV value '):mpv=int(l.split()[-1])
 elif l.startswith('setoption name EvalFile value '):print('info string EvalFile loaded: hidden 768',flush=True)
 elif l=='isready':print('readyok',flush=True)
 elif l.startswith('position fen '):b=chess.Board(l[13:])
 elif l.startswith('position startpos moves '):
  b=chess.Board()
  for m in l[24:].split():b.push_uci(m)
 elif l.startswith('go nodes'):
  n=int(l.split()[2]); n+=int(os.environ.get('FAKE_OVER','0'))
  moves=list(b.legal_moves)
  pinned=json.loads(os.environ.get('FAKE_LINE','{}'))
  if b.fen() in pinned:
   chosen=b.parse_uci(pinned[b.fen()]); moves=[chosen]+[m for m in moves if m!=chosen]
  allowed=l.split()[4:] if 'searchmoves' in l.split() else [m.uci() for m in moves]
  moves=[m for m in moves if m.uci() in allowed][:1]
  score=100 if not pinned or b.fen() not in pinned or moves[0].uci()==pinned[b.fen()] else -100
  for i,m in enumerate(moves,1):print(f'info depth 3 seldepth 4 multipv {i} score cp {score} nodes {n} pv {m.uci()}')
  print(f'info string ram72 nodes {n} score {score} depth 3 completed {moves[0]} played {moves[0]} hidden 768')
  print('bestmove '+str(moves[0]),flush=True)
 elif l=='quit':break
