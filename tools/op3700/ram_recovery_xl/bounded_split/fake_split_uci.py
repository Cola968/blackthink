#!/usr/bin/env python3
"""Synthetic test fixture only, NOT an engine."""
import os,sys,chess,json
b=chess.Board()
for l in sys.stdin:
 l=l.strip()
 if l=='uci':print('id name synthetic\nuciok',flush=True)
 elif l.startswith('setoption name EvalFile value '):print('info string EvalFile loaded: hidden 768',flush=True)
 elif l=='isready':print('readyok',flush=True)
 elif l=='ucinewgame':b=chess.Board()
 elif l.startswith('position fen '):b=chess.Board(l[13:])
 elif l.startswith('position startpos moves '):
  b=chess.Board()
  for m in l[24:].split():b.push_uci(m)
 elif l.startswith('go nodes'):
  parts=l.split();n=int(parts[2])+int(os.environ.get('FAKE_OVER','0'))
  if 'searchmoves' in parts:legal=parts[parts.index('searchmoves')+1:]
  else:legal=sorted(m.uci() for m in b.legal_moves)
  # Ordered CP values from a deterministic lexical map; synthetic fixture only.
  universe=sorted(m.uci() for m in b.legal_moves)
  u=legal[0];s=100-20*universe.index(u)
  if os.environ.get('FAKE_OUTSIDE')=='1':u=universe[-1]
  bound=' lowerbound' if os.environ.get('FAKE_BOUND')=='1' else ''
  print(f'info depth 3 seldepth 4 score cp {s}{bound} nodes {n} pv {u}')
  print(f'info string ram72 nodes {n} score {s} depth 3 completed {u} played {u} hidden 768')
  print('bestmove '+u,flush=True)
 elif l=='quit':break
