#!/usr/bin/env python3
"""Read-only measured representation-size proof, existing E070 fresh rows only.
No new data, no training or production permission. Emits aggregates only.
This is a lossless representation prototype, not a normative dataset writer."""
import hashlib,json,gzip,sys
from pathlib import Path
import chess
root=Path(sys.argv[1] if len(sys.argv)>1 else ".")
F=root/"day25-expansion/fresh-pilot"; A=root/"day25-expansion/fresh80k"
def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(f):
 with f.open("rb")as x:return hashlib.file_digest(x,"sha256").hexdigest()
def js(r):return json.dumps(r,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()+b"\n"
def objsha(r):return hashlib.sha256(js(r)).hexdigest()
def lines(rs):return b"".join(js(r)for r in rs)
g=json.loads((A/"FRESH80K-GATE.json").read_text())
raw_path=A/"MATCHED-FRESH80K-ROWS.jsonl"
need(sha(raw_path)==g["matched_sha256"],"row receipt")
rows=list(map(json.loads,raw_path.open()));need(len(rows)==3483,"count")
e=json.load((F/"FRESH-RESEARCH-GATE.json").open())
need(sha(F/"FRESH-CONTRACT.json")==e["source_contract_sha256"],"parent contract")
report=json.load((F/"DATA-REPORT.json").open())
game_path=F/"COMPLETE-GAMES.jsonl"
need(sha(game_path)==report["complete_games_sha256"],"complete game bytes")
gids={r["game_id"] for r in rows}
games={q["game_id"]:q for q in map(json.loads,game_path.open()) if q["game_id"] in gids}
need(len(games)==len(gids)==1265,"unique games")
moves_and_fen={}
# Replay each full complete game exactly once; record only requested position FENs.
need_plies={gid:set()for gid in games}
for r in rows:need_plies[r["game_id"]].add(r["ply"])
actual_plies=0
for gid,game in games.items():
 b=chess.Board()
 for i,u in enumerate(game["moves"],1):
  m=chess.Move.from_uci(u);need(m in b.legal_moves,"illegal game");b.push(m);actual_plies+=1
  if i in need_plies[gid]:moves_and_fen[gid,i]=(b.fen(en_passant="fen"),game["moves"][:i])
 need(b.result(claim_draw=False)==game["result"] or (game["result"]=="1/2-1/2" and (b.is_repetition(3) or b.is_fifty_moves())),"termination mismatch")
# Compact retains every original metadata field; lossless by actual reconstruction.
drop={"history_moves","true_fen","actual2500","best2500","label2500","actual20000","best20000","label20000","actual80000","best80000","label80000"}
position_rows=[];labels={str(d):[]for d in (2500,20000,80000)}
for r in rows:
 p={k:v for k,v in r.items()if k not in drop}
 fen,hist=moves_and_fen[r["game_id"],r["ply"]]
 need(fen==r["true_fen"] and hist==r["history_moves"],"source row state mismatch")
 need(objsha(games[r["game_id"]])==r["game_sha256"],"game sha mismatch")
 p.update(fen_sha256=hashlib.sha256(fen.encode()).hexdigest(),history_sha256=objsha(hist))
 position_rows.append(p)
 for d in (2500,20000,80000):
  labels[str(d)].append(dict(id=r["id"],actual_nodes=r[f"actual{d}"],bestmove=r[f"best{d}"],cp=r[f"label{d}"]))
for i,r in enumerate(rows):
 p=dict(position_rows[i]);fen,hist=moves_and_fen[p["game_id"],p["ply"]]
 need(p.pop("fen_sha256")==hashlib.sha256(fen.encode()).hexdigest() and p.pop("history_sha256")==objsha(hist),"restore proof mismatch")
 p.update(true_fen=fen,history_moves=hist)
 for d in (2500,20000,80000):
  z=labels[str(d)][i];need(z["id"]==p["id"],"restore arm mismatch")
  p.update({f"actual{d}":z["actual_nodes"],f"best{d}":z["bestmove"],f"label{d}":z["cp"]})
 need(p==r,"lossless restoration failed")
gb=lines(games.values()); rb=lines(rows); pb=lines(position_rows); arms={k:lines(v)for k,v in labels.items()}
def compressed(v):return len(gzip.compress(v,compresslevel=6,mtime=0))
raw_before=len(gb)+len(rb);raw_after=len(gb)+len(pb)+sum(map(len,arms.values()))
zip_before=compressed(gb)+compressed(rb);zip_after=compressed(gb)+compressed(pb)+sum(compressed(v)for v in arms.values())
print(json.dumps(dict(status="LOSSLESS_PROOF_NOT_NEW_DATA",rows=len(rows),games=len(games),full_game_replay_plies=actual_plies,restored_rows=len(rows),old_raw=raw_before,compact_raw=raw_after,raw_difference=raw_after-raw_before,old_gzip6=zip_before,compact_gzip6=zip_after,gzip_difference=zip_after-zip_before,game_bytes=len(gb),positions_reference_bytes=len(pb),label_arm_bytes={k:len(v)for k,v in arms.items()},source_matched_sha256=sha(raw_path),scope="local representation only of matched rows + required games; excludes original raw worker receipts, archives, packs, models; no storage-floor reductions",training_authorized=False),sort_keys=True))
