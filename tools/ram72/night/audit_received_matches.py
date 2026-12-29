"""Read-only raw PGN receipt audit; unlike the frozen-manifest verifier this
checks the observed pairs and book membership, not prior assignment proof."""
import argparse,collections,hashlib,io,json,math,zipfile
import chess,chess.pgn,numpy as np
def check(ok,msg):
 if not ok: raise ValueError(msg)
def elo(x):return 400*np.log10(x/(1-x))
def score(h): return .5 if h["Result"]=="1/2-1/2" else float((h["White"]=="A")== (h["Result"]=="1-0"))
def audit(z,name,expected,tc,book):
 data=z.read(name); f=io.TextIOWrapper(io.BytesIO(data),encoding="utf-8-sig",errors="strict")
 seen={};all_games=[];dup=[];terms=collections.Counter();plies=0;valid=0;opening_members=0
 while (g:=chess.pgn.read_game(f)) is not None:
  h=g.headers;check(not g.errors,"PGN parse error")
  check(set([h["White"],h["Black"]])=={"A","B"},"participant inconsistency")
  check(h["Result"] in ("1-0","0-1","1/2-1/2"),"unfinished")
  check(h.get("TimeControl")==tc,"clock mismatch")
  t=h.get("Termination","").lower();check(t in ("normal","adjudication"),"fault or ambiguous termination "+t)
  b=g.board();check(b.is_valid(),"invalid start position"); start=b.fen(); bookkey=b.epd()
  opening_members+=bookkey in book
  p=0
  for m in g.mainline_moves():
   check(m in b.legal_moves,"illegal move");b.push(m);p+=1
  check(p==int(h["PlyCount"]),"ply count mismatch")
  if t=="normal" and b.is_game_over(claim_draw=False):
   check(b.result(claim_draw=False)==h["Result"],"natural terminal/result mismatch")
   valid+=1
  terms[t]+=1;plies+=p
  k=(h["Round"],h["White"]);r=(start,score(h),h["GameStartTime"],h["GameEndTime"],t)
  if k in seen:
   check(seen[k][0]==r[0],"resumed duplicate different opening")
   check(seen[k][2]<r[2],"duplicate not time ordered")
   dup.append((seen[k][1],r[1]))
  seen[k]=r;all_games.append(r)
 check(len(seen)==expected,"unexpected counted number")
 pairs=collections.defaultdict(dict)
 for (round,color),r in seen.items():pairs[round][color]=r
 S=[];starts=set()
 for r in pairs.values():
  check(set(r)=={"A","B"},"incomplete pair");check(r["A"][0]==r["B"][0],"different opening within pair")
  check(r["A"][0] not in starts,"duplicate opening across pairs");starts.add(r["A"][0]);S.append(r["A"][1]+r["B"][1])
 s=np.asarray(S);rng=np.random.default_rng(20261229);bs=s[rng.integers(0,len(s),(10000,len(s)))].mean(axis=1)/2
 c=collections.Counter(r[1] for r in seen.values());ci=np.quantile(elo(np.clip(bs,1e-8,1-1e-8)),[.025,.975])
 return dict(file=name,sha256=hashlib.sha256(data).hexdigest(),raw_games=len(all_games),counted=len(seen),pairs=len(pairs),pairs_legal= True,raw_plies=plies,wdl=[c[1],c[.5],c[0]],penta=[int((s==p).sum()) for p in (0,.5,1,1.5,2)],elo=float(elo(s.mean()/2)),paired_bootstrap95=list(map(float,ci)),all_games_elo=float(elo(np.mean([r[1] for r in all_games]))),earlier_later_scores=dup,termination=dict(terms),natural_terminal_verified=valid,raw_book_members=opening_members,limitations="observed legal pairs checked, but frozen assignment, engine hashes, timing and adjudicated evals not independently proven")
def main():
 a=argparse.ArgumentParser();a.add_argument("zip");a.add_argument("out");o=a.parse_args()
 with zipfile.ZipFile(o.zip) as z:
  lines=z.read("openings-final-3000.epd").decode().splitlines();book={chess.Board.from_epd(l)[0].epd() for l in lines}
  report={"expected_book_lines":len(lines),"unique_book_epd":len(book),"audits":[]}
  for n,e,tc in [("matches/final-10s.pgn",3000,"10+0.1"),("matches/final-60s.pgn",200,"60+0.6"),("matches/final-stash37.pgn",1000,"10+0.1")]:
   one=audit(z,n,e,tc,book);report["audits"].append(one); print(json.dumps(one),flush=True)
 with open(o.out,"x") as f:json.dump(report,f,indent=2)
if __name__=="__main__":main()
