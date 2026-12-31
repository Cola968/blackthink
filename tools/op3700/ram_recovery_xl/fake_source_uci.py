#!/usr/bin/env python3
"""Synthetic test fixture only, NOT an engine."""
import os,sys,json,chess
b=chess.Board();pinned=json.loads(os.environ['FAKE_SOURCE_LINE'])
for line in sys.stdin:
 l=line.strip()
 if l=='uci':print('id name synthetic\nuciok',flush=True)
 elif l.startswith('setoption name EvalFile value '):print('info string EvalFile loaded: hidden 768',flush=True)
 elif l=='isready':print('readyok',flush=True)
 elif l.startswith('position startpos'):
  b=chess.Board()
  for m in l.split()[3:]:b.push_uci(m)
 elif l.startswith('go nodes '):
  t=l.split();n=int(t[2])+int(os.environ.get('FAKE_SOURCE_OVER','0'));legal=sorted(m.uci() for m in b.legal_moves)
  if len(t)>3:legal=t[4:]
  wanted=pinned[b.fen()]
  u=wanted if wanted in legal else legal[0];cp=100 if wanted in legal else -100
  print(f'info depth 3 seldepth 4 score cp {cp} nodes {n} pv {u}')
  print(f'info string ram72 nodes {n} score {cp} depth 3 completed {u} played {u} hidden 768')
  print(f'bestmove {u}',flush=True)
 elif l=='quit':break
