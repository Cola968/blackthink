"""EVAL_ONLY independent frozen legal move inventory; no engine or scoring.
Run from project workspace; optional --out writes private aggregate+inventory only.
Rare strata retained first, remaining roots deterministic hash stratified by phase/game.
"""
import argparse,collections,hashlib,json,pathlib,sys
import chess,chess.pgn
from verify_night_selfplay import orbit,sha
ROOT=pathlib.Path("blackthink-audit/ram72/calibration")
PGN=ROOT/"calibration-20261230.pgn"
AG=ROOT/"failure-screen-20261230/see-promotion-fix/cases.json"
KEYS=ROOT/"calibration-eval-only.hex"
PIN="87d967aae0c08464cd180b4923cf4e3c6335f53250fa94b5fd073b4b191e1441"
def hashkey(x): return hashlib.sha256(("SEE-20261230-v1:"+x).encode()).hexdigest()
def group(g):
 return str(g.headers["Round"])+":"+g.headers["White"]+":"+g.headers["Black"]
def phase(b):
 n=sum((1 if p.piece_type in (2,3) else 2 if p.piece_type==4 else 4 if p.piece_type==5 else 0) for p in b.piece_map().values())
 return "end" if n<=8 else "mid" if n<=18 else "early"
def classify(b,m):
 c=set();t=m.to_square;st=b.turn
 if b.is_capture(m): c.add("capture")
 if m.promotion:
  c.add("promotion_"+chess.piece_symbol(m.promotion))
  c.add("promotion_capture" if b.is_capture(m) else "promotion_quiet")
 if b.is_en_passant(m):c.add("ep")
 if b.piece_type_at(m.from_square)==6:c.add("king_initial_legal")
 pre={col:b.attackers_mask(col,t) for col in (True,False)}
 for col in (True,False):
  if any(b.is_pinned(col,s) for s in chess.scan_forward(pre[col])): c.add("pinned_attacker_root")
 if chess.square_rank(t) in (0,7):
  pc=(chess.square_rank(t)==7)
  if pre[pc]&b.pieces_mask(chess.PAWN,pc)&~chess.BB_SQUARES[m.from_square]:c.add("promotion_recapture_latent")
 b.push(m)
 try:
  if any(b.is_pinned(b.turn,s) for s in chess.scan_forward(b.attackers_mask(b.turn,t))):c.add("pinned_attacker_reply")
  replies=list(b.generate_legal_captures(to_mask=chess.BB_SQUARES[t]))
  if any(x.promotion for x in replies):
   c.add("promotion_recapture_legal")
   for r in replies:
    if r.promotion:c.add("promotion_recapture_"+chess.piece_symbol(r.promotion))
  if any(b.piece_type_at(x.from_square)==6 for x in replies):c.add("king_reply_legal")
  if b.king(b.turn) is not None and b.attackers_mask(b.turn,t)&b.pieces_mask(chess.KING,b.turn) and not any(b.piece_type_at(x.from_square)==6 for x in replies):c.add("king_reply_illegal")
  for col in (True,False):
   extra=b.attackers_mask(col,t)&~pre[col]
   if extra&(b.pieces_mask(chess.BISHOP,col)|b.pieces_mask(chess.ROOK,col)|b.pieces_mask(chess.QUEEN,col)):c.add("xray_slider_new_attack")
 finally:b.pop()
 if c=={"capture"}:c.add("ordinary_only")
 return sorted(c)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--out",type=pathlib.Path);a=ap.parse_args()
 assert sha(PGN)==PIN
 exclude={orbit(chess.Board(x["fen"])) for x in json.loads(AG.read_text())}
 protect={bytes.fromhex(x.strip()) for x in KEYS.open()}
 groups=collections.defaultdict(list); seen=set(); raw=collections.Counter();phase_raw=collections.Counter();n=0;skips=collections.Counter()
 allp=[]; scopes=collections.Counter()
 with PGN.open() as f:
  while (g:=chess.pgn.read_game(f)):
   n+=1;assert not g.errors
   if n==325:continue
   gid=group(g); b=g.board();hist=[]
   assert b==chess.Board()
   for node in g.mainline():
    m=node.move;assert m in b.legal_moves
    if len(hist)>=16 and (b.turn==(g.headers["White"]=="G3")):
     k=orbit(b)
     if k in exclude:skips["AG08_root_orbit"]+=1
     elif k in seen:skips["duplicate_orbit"]+=1
     else:
      seen.add(k);assert k in protect
      candidates=sorted((x for x in b.legal_moves if b.is_capture(x) or x.promotion),key=lambda x:x.uci())
      if candidates:
       rows=[{"move":x.uci(),"tags":classify(b,x)} for x in candidates]
       tags=set(t for x in rows for t in x["tags"]);ph=phase(b)
       rr=dict(gid=gid,game=n,ply=len(hist),history=list(hist),fen=b.fen(),key=k.hex(),phase=ph,rows=rows)
       allp.append(rr);groups[(gid,ph)].append(rr);phase_raw[ph]+=len(rows)
       for r in rows:raw.update(r["tags"])
    b.push(m);hist.append(m.uci())
 rare=lambda r:any(t.startswith("promotion_") or t=="ep" for x in r["rows"] for t in x["tags"])
 rank=lambda r:hashkey(r["gid"]+":"+str(r["ply"]))
 selected={r["key"]:r for r in allp if rare(r)}
 # Evenly seed each phase/game, then fill if under target. Rare roots always included.
 for g,xs in sorted(groups.items()):
  for r in sorted(xs,key=rank)[:5]:selected[r["key"]]=r
 count=sum(len(r["rows"]) for r in selected.values())
 # exact caps require prefix of deterministic ranking only; preserve all promotion variants per root
 if count<20000:
  for r in sorted(allp,key=rank):
   if r["key"] not in selected:
    selected[r["key"]]=r;count+=len(r["rows"])
    if count>=20000:break
 rows=sorted(selected.values(),key=lambda r:(r["game"],r["ply"]))
 assert 10000<=count<=30000 and len(rows)>1000
 stats=collections.Counter();support=collections.defaultdict(set);rg=collections.defaultdict(set);ph=collections.Counter()
 for r in rows:
  ph[r["phase"]]+=len(r["rows"])
  for x in r["rows"]:
   for t in x["tags"]: stats[t]+=1;support[t].add(r["key"]);rg[t].add(r["gid"])
 inventory="".join(json.dumps(r,sort_keys=True,separators=(",",":"))+"\n" for r in rows)
 ks="".join(k+"\n" for k in sorted(selected))
 result=dict(scope="EVAL_ONLY: metadata only; no oracle or engine queries",pgn_sha=sha(PGN),prior_cases_sha=sha(AG),protected_keys_sha=sha(KEYS),source_pgn_games=n,excluded_prior_roots=len(exclude),skips=dict(skips),candidate_pool_positions=len(allp),candidate_pool_moves=sum(phase_raw.values()),candidate_pool_tag_counts=dict(raw),candidate_pool_phase_counts=dict(phase_raw),selected_games=len(set(r["gid"] for r in rows)),selected_positions=len(rows),selected_moves=count,phase_moves=dict(ph),tags={t:dict(moves=stats[t],positions=len(support[t]),games=len(rg[t])) for t in sorted(stats)},inventory_sha=hashlib.sha256(inventory.encode()).hexdigest(),key_sha=hashlib.sha256(ks.encode()).hexdigest(),limitations="Deliberately biased to rare phenomena and equal game/phase seeds, only G3 STM own calibration game roots post-book. Shared games not IID. Xray and pin tags classify root/immediate geometry, not proven oracle impact. No testing of engine or label; entire calibration trajectory already protected. Numerical game 325 excluded.")
 if a.out:
  a.out.mkdir(exist_ok=False,parents=True);(a.out/"inventory.jsonl").write_text(inventory);(a.out/"eval-only-orbits.hex").write_text(ks);(a.out/"manifest.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
 print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
