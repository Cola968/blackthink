import json, hashlib, collections, chess
from pathlib import Path
p=Path("day25-expansion/fresh-pilot/COMPLETE-GAMES.jsonl")
games=list(map(json.loads,p.open()))
games=sorted(games,key=lambda q:hashlib.sha256(("AG05-SUPPLY-V1:"+q["game_id"]).encode()).hexdigest())[:300]
counts=collections.Counter(); bygame=collections.defaultdict(set); plies=0
for g in games:
 b=chess.Board()
 for i,u in enumerate(g["moves"],1):
  m=chess.Move.from_uci(u)
  if m not in b.legal_moves:raise ValueError("illegal game")
  b.push(m);plies+=1
  if i<16 or i==len(g["moves"]) or (i-16)%3 or b.is_game_over() or b.is_repetition(3):continue
  counts["candidate"]+=1
  legal=list(b.legal_moves)
  attrs={"check":b.is_check(),"legal_ep":b.has_legal_en_passant(),"repetition2":b.is_repetition(2),"halfmove50":b.halfmove_clock>=50,"promotion":any(x.promotion for x in legal),"moves_le8":len(legal)<=8}
  for k,v in attrs.items():
   if v:counts[k]+=1;bygame[k].add(g["game_id"])
print(json.dumps(dict(games=len(games),plies=plies,counts=counts,game_supply={k:len(v)for k,v in bygame.items()},scope="candidate ceiling only; no known/prior/holdout exclusion, no selected positions, no teacher labels"),sort_keys=True))

