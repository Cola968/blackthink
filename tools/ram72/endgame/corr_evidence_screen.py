"""CorrEvidence fixed-node strength SCREEN: 100 paired fresh own opening starts, 10k nodes.
Read-only source freeze / bounded single-CPU paired games / independent replay audit.
No training, ranking, or time match. Complete pairs only; any missing pair fails screen.
"""
import argparse,collections,hashlib,json,math,pathlib,random,re,time
import chess,chess.engine,numpy as np
from verify_night_selfplay import orbit,sha,require
NPAIRS=100;BUDGET=10000;MAX_PLIES=400;SEED=370020261233
BIN="e080f87241369cd3a1113b0ecfa0284432a33d61c7eebcc2e0dde1719bfb8064"
NET="73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1"
QUALITY="9bf514bd68948fd9636eb3d97aa5a798493bac916b6f81450515e59af08911a2"
def stable(*x):return int.from_bytes(hashlib.sha256("|".join(map(str,x)).encode()).digest()[:8],"big")
def check(p,h):require(sha(p)==h,"wrong SHA "+str(p))
def pins(xs):
 out=[]
 for v in xs:
  h,n=v.split(":",1);require(re.fullmatch(r"[a-f0-9]{64}",h),"pin SHA");p=pathlib.Path(n).resolve();check(p,h);out.append((h,p))
 return out
def dump(p,x):
 with p.open("x") as f:json.dump(x,f,indent=2,sort_keys=True);f.write("\n")
def board(hist):
 b=chess.Board()
 for x in hist:b.push(b.parse_uci(x))
 require(b.is_valid(),"invalid board")
 return b
def terminal(b):
 o=b.outcome(claim_draw=False)
 if o:return o.result(),o.termination.name
 # Optional claims are logged, never assigned as terminal outcomes in this screen.
 return None,None
def claims(b):
 current3=b.is_repetition(3);current50=b.is_fifty_moves()
 return dict(current3=current3,current50=current50,prospective3=(not current3 and b.can_claim_threefold_repetition()),prospective50=(not current50 and b.can_claim_fifty_moves()))
def freeze(a):
 root=pathlib.Path(a.root).resolve();qual=pathlib.Path(a.quality);check(qual,QUALITY)
 qs=json.loads(qual.read_text());require(qs["total_rows"]==2744065,"wrong inventory")
 dig_specs=pins(a.digest);require(len(dig_specs)>=2,"historical + UHO digests required")
 digs=[]
 for h,p in dig_specs:
  require(p.stat().st_size>0 and p.stat().st_size%8==0,"bad digest")
  d=np.memmap(p,dtype="<u8",mode="r");require(np.all(d[1:]>d[:-1]),"digest not monotonic");digs.append(d)
 extra=pins(a.exclude);require(extra,"exact protected sources required")
 known=set()
 for h,p in extra:
  for x in p.open():
   k=bytes.fromhex(x.strip());require(len(k)==25,"bad orbit");known.add(k)
 gid_specs=pins(a.prior_ids);require(len(gid_specs)>=3,"explicit prior source game exclusions required")
 old=set()
 for h,p in gid_specs:
  if p.suffix==".json":
   j=json.loads(p.read_text())
   if isinstance(j,list):old.update(int(x) for x in j)
   elif "starts" in j:old.update(int(x["game_id"]) for x in j["starts"] if "game_id" in x)
   elif "selected" in j:old.update(int(x["gid"]) for x in j["selected"])
   elif "seeds" in j:old.update(int(x["source_gid"]) for x in j["seeds"])
   else:raise ValueError("unrecognized GID manifest")
  else:old.update(int(x.strip()) for x in p.open() if x.strip())
 require(len(old)>=384,"prior 256+128+other diagnostics missing")
 def is_known(k):
  if k in known:return True
  x=np.uint64(int.from_bytes(hashlib.sha256(k).digest()[:8],"little"))
  for d in digs:
   i=int(np.searchsorted(d,x))
   if i<len(d) and d[i]==x:return True
  return False
 chosen=[];used=set();ids=set(old);counts=collections.Counter();scanned=[]
 for loc,h in sorted(qs["receipts"].items(),key=lambda z:stable(SEED,z[0])):
  p=(root/loc).resolve();require(p.is_relative_to(root),"path escape");check(p,h);r=json.loads(p.read_text());require(r["status"]=="VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY","not verified")
  if p.parent.name=="scout-verified":continue
  # The worker ledger hash certifies verified complete terminal game inventory;
  # individual chosen histories independently replayed to actual natural end below.
  for w in r["workers"]:
   bdir=p.parent.parent/w["path"];rp=bdir/"receipt.json";check(rp,w["receipt_sha256"]);wr=json.loads(rp.read_text())
   gpath=bdir/"games.jsonl";check(gpath,wr["ledger_sha256"])
   for ln in gpath.open():
    g=json.loads(ln);gid=g["game_id"];gb=g["budget"]
    if gid in ids or gb not in (10000,20000) or counts[gb]>=50:continue
    hist=list(g["prefix"]);b=board(hist);candidates=[]
    for i,m in enumerate(g["search"]):
     k=orbit(b);ply=len(hist)
     # Opening/early middle with source-teacher shallow balanced, non-mate score;
     # selection uses pre-existing score/position, not original outcome or CorrEvidence.
     npm=sum(len(b.pieces(t,col))*v for t,v in ((2,3),(3,3),(4,5),(5,9)) for col in (True,False))
     if 16<=ply<=32 and not b.is_check() and npm>=24 and m.get("aligned") is True and m.get("completed_depth",0)>0 and m.get("cp") is not None and abs(m["cp"])<=150 and k not in used and not is_known(k) and terminal(b)[0] is None:
      candidates.append((stable(SEED,gid,i),dict(id=gid,game_id=gid,game_seed=g["seed"],source_budget=gb,history=hist.copy(),fen=b.fen(en_passant="fen"),feature_orbit=k.hex(),source_receipt=loc,source_receipt_sha256=h,worker_receipt_sha256=w["receipt_sha256"],source_search_ply=i,source_score=m["cp"],scope="EVAL_ONLY")))
     b.push(b.parse_uci(m["uci"]));hist.append(m["uci"])
    require(b.outcome(claim_draw=False) is not None and b.outcome(claim_draw=False).result()==g["result"],"original natural result mismatch")
    if candidates:
     _,s=min(candidates,key=lambda v:v[0]);chosen.append(s);ids.add(gid);used.add(bytes.fromhex(s["feature_orbit"]));counts[gb]+=1
    if len(chosen)==NPAIRS:break
   if len(chosen)==NPAIRS:break
  scanned.append(loc)
  if len(chosen)==NPAIRS:break
 require(counts=={10000:50,20000:50},"opening cohort underfilled "+str(counts))
 chosen.sort(key=lambda s:stable(SEED,"pair",s["id"]))
 o=pathlib.Path(a.out);o.mkdir(exist_ok=False)
 m=dict(schema="CORR_EVIDENCE_SCREEN_V1",scope="EVAL_ONLY",budget=BUDGET,pairs=NPAIRS,seed=SEED,max_plies=MAX_PLIES,selection="old own verified terminal trajectories, 16-32 ply, |source CP|<=150, npm>=24, aligned, 50/source budget, one game/start orbit, no outcome-based selection",claim_policy="natural outcome first; record legal current/prospective threefold/50 move claims without terminating or relabeling; no score adjudication; unresolved cap incomplete",quality_sha=QUALITY,digest_pins=[[h,str(p)] for h,p in dig_specs],exclude_pins=[[h,str(p)] for h,p in extra],gid_exclusions=[[h,str(p)] for h,p in gid_specs],scanned_receipts=scanned,starts=chosen)
 dump(o/"manifest.json",m)
 (o/"eval-only-source-game-ids.txt").write_text("".join(str(s["game_id"])+"\n" for s in chosen))
 (o/"eval-only-starts.hex").write_text("".join(k.hex()+"\n" for k in sorted(used)))
 print(json.dumps({"pairs":len(chosen),"manifest_sha":sha(o/"manifest.json"),"old_gid_count":len(old)}))
TELE=re.compile(r"ram72 nodes (\d+) score (-?\d+) depth (\d+) completed (\S+) played (\S+) hidden (\d+)")
def configure(e,net,flag):
 require(all(k in e.options for k in ("CorrEvidence","CorrEvidenceDiag","Threads","Hash","EvalFile","OwnBook")),"uci option missing")
 require(e.options["CorrEvidence"].default==0 and e.options["CorrEvidenceDiag"].default==0,"bad default")
 e.configure({"Threads":1,"Hash":64,"EvalFile":str(net),"OwnBook":False,"CorrEvidence":flag,"CorrEvidenceDiag":0})
def game(s,engines,candwhite,dline,remaining_nodes):
 b=board(s["history"]);require(b.fen(en_passant="fen")==s["fen"] and orbit(b).hex()==s["feature_orbit"] and terminal(b)[0] is None,"bad frozen start")
 moves=[];result=None;reason="PLY_CAP";marker=(s["id"],candwhite);used_nodes=0
 for _ in range(MAX_PLIES):
  result,term=terminal(b)
  if result is not None:reason=term;break
  if time.monotonic()>=dline:reason="DEADLINE";break
  if remaining_nodes-used_nodes<BUDGET+max(64,BUDGET//100):reason="NODE_CAP";break
  claim=claims(b)
  cand=b.turn==candwhite;e=engines[cand]
  q=e.play(b,chess.engine.Limit(nodes=BUDGET),game=marker,info=chess.engine.INFO_ALL)
  t=TELE.fullmatch(q.info.get("string",""));require(t and q.move is not None and q.move in b.legal_moves and q.move.uci()==t[5] and int(t[6])==768,"bad telemetry/move")
  nodes=int(t[1]);require(0<nodes<=BUDGET+max(64,BUDGET//100),"node overrun")
  used_nodes+=nodes; moves.append(dict(uci=q.move.uci(),candidate=cand,nodes=nodes,cp=int(t[2]),depth=int(t[3]),aligned=t[4]==t[5],claims=claim));b.push(q.move)
 else:
  result,term=terminal(b)
  if result is not None:reason=term
 score=None if result is None else .5 if result=="1/2-1/2" else float(result==("1-0" if candwhite else "0-1"))
 return dict(scope="EVAL_ONLY",id=s["id"],candidate_white=candwhite,moves=moves,result=result,termination=reason,candidate_score=score)
def run(a):
 mf=pathlib.Path(a.manifest);check(mf,a.manifest_sha);m=json.loads(mf.read_text());require(m["schema"]=="CORR_EVIDENCE_SCREEN_V1" and m["pairs"]==NPAIRS and m["budget"]==BUDGET and len(m["starts"])==100,"manifest mismatch")
 exe=pathlib.Path(a.exe).resolve();net=pathlib.Path(a.net).resolve();check(exe,BIN);check(net,NET)
 o=pathlib.Path(a.out);o.mkdir(exist_ok=False);start=time.monotonic();end=start+a.seconds;c=collections.Counter()
 # Fixed seed, full planned pair order, no result based selection.
 with (o/"games.jsonl").open("x") as f,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as on,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as off:
  configure(on,net,1);configure(off,net,0)
  for i,s in enumerate(m["starts"]):
   if time.monotonic()>=end:break
   for cw in (True,False) if i%2==0 else (False,True):
    if time.monotonic()>=end:break
    g=game(s,{True:on,False:off},cw,end,800000000-c["nodes"]);f.write(json.dumps(g,separators=(",",":"))+"\n");f.flush()
    c["games"]+=1;c["nodes"]+=sum(x["nodes"] for x in g["moves"]);c["plies"]+=len(g["moves"]);c[g["termination"]]+=1
 r=dict(scope="EVAL_ONLY",status="COMPLETE_SCHEDULE" if c["games"]==2*NPAIRS else "PARTIAL_SCHEDULE",manifest_sha=sha(mf),bin_sha=BIN,net_sha=NET,node_budget=BUDGET,seconds=time.monotonic()-start,counts=dict(c),ledger_sha=sha(o/"games.jsonl"))
 dump(o/"receipt.json",r);print(json.dumps(r))
def audit(a):
 mf=pathlib.Path(a.manifest);check(mf,a.manifest_sha);m=json.loads(mf.read_text());f=pathlib.Path(a.run);r=json.loads((f/"receipt.json").read_text())
 require(r["manifest_sha"]==a.manifest_sha and r["bin_sha"]==BIN and r["net_sha"]==NET,"receipt mismatch");check(f/"games.jsonl",r["ledger_sha"])
 starts={s["id"]:s for s in m["starts"]};seen={};keys=set();nodes=plies=0;term=collections.Counter();wdl=collections.Counter();claim_games={};claim_counts=collections.Counter()
 for l in (f/"games.jsonl").open():
  g=json.loads(l);s=starts[g["id"]];key=(g["id"],g["candidate_white"]);require(key not in seen,"duplicate")
  b=chess.Board()
  for u in s["history"]:b.push(b.parse_uci(u))
  require(b.fen(en_passant="fen")==s["fen"] and orbit(b).hex()==s["feature_orbit"],"start integrity")
  keys.add(orbit(b));first_claim=None;loser_claim=False;winner_claim=False
  for q in g["moves"]:
   require(terminal(b)[0] is None and q["candidate"]==(b.turn==g["candidate_white"]),"move after result/side mismatch")
   cl=claims(b);require(q["claims"]==cl,"claim telemetry mismatch")
   if any(cl.values()):
    if first_claim is None:first_claim={"candidate":q["candidate"],"ply":plies,"flags":cl}
    for flag,v in cl.items():claim_counts[flag]+=int(v)
    if g["result"] in ("1-0","0-1"):
     cw=b.turn==(g["result"]=="1-0");winner_claim|=cw;loser_claim|=not cw
   require(0<q["nodes"]<=BUDGET+max(64,BUDGET//100),"node violation");nodes+=q["nodes"];plies+=1
   b.push(b.parse_uci(q["uci"]));keys.add(orbit(b))
  actual,reason=terminal(b)
  if actual is not None:require(g["result"]==actual and g["termination"]==reason,"result replay mismatch")
  else:require(g["result"] is None and g["termination"] in ("PLY_CAP","DEADLINE","NODE_CAP"),"unknown converted to draw")
  if g["termination"]=="PLY_CAP":require(len(g["moves"])==MAX_PLIES,"short cap")
  score=None if g["result"] is None else .5 if g["result"]=="1/2-1/2" else float(g["result"]==("1-0" if g["candidate_white"] else "0-1"))
  require(score==g["candidate_score"],"score mismatch");seen[key]=score;term[g["termination"]]+=1
  claim_games[key]={"first":first_claim,"loser_claim":loser_claim,"winner_claim":winner_claim}
 require(len(seen)==r["counts"].get("games",0) and nodes==r["counts"].get("nodes",0) and plies==r["counts"].get("plies",0),"receipt count mismatch")
 pairs=[];sensitivity=[];claim_game_stats=collections.Counter()
 for s in m["starts"]:
  aa,bb=seen.get((s["id"],True)),seen.get((s["id"],False))
  if aa is None or bb is None:continue
  pairs.append((aa+bb)/2)
  c1,c2=[claim_games[(s["id"],cw)] for cw in (True,False)]
  # Sensitivity only, not primary: counterfactual always-claim would turn any game with a claim into draw.
  sensitivity.append(((.5 if c1["first"] else aa)+(.5 if c2["first"] else bb))/2)
  for c0 in (c1,c2):
   claim_game_stats["games_with_claim"]+=bool(c0["first"]);claim_game_stats["loser_had_claim"]+=c0["loser_claim"];claim_game_stats["winner_had_claim"]+=c0["winner_claim"]
  for x in (aa,bb):wdl["W" if x==1 else "D" if x==.5 else "L"]+=1
 def elo(p):return 400*math.log10(p/(1-p)) if 0<p<1 else None
 stats={}
 if pairs:
  score=sum(pairs)/len(pairs);rng=random.Random(SEED);boot=sorted(sum(rng.choices(pairs,k=len(pairs)))/len(pairs) for _ in range(10000));ci=[boot[250],boot[9749]]
  stats=dict(score=score,elo_equiv=elo(score),score_ci95=ci,elo_ci95=[elo(x) for x in ci],always_claim_counterfactual_score=sum(sensitivity)/len(sensitivity),always_claim_counterfactual_elo=elo(sum(sensitivity)/len(sensitivity)))
 o=pathlib.Path(a.out);o.mkdir(exist_ok=False)
 (o/"eval-only-orbits.hex").write_text("".join(k.hex()+"\n" for k in sorted(keys)))
 report=dict(scope="EVAL_ONLY",status="SCREEN_POSITIVE_ONLY" if len(pairs)==NPAIRS and stats.get("score_ci95",[0])[0]>.5 else "INCONCLUSIVE_OR_NEGATIVE_SCREEN",pairs_complete=len(pairs),pairs_missing=NPAIRS-len(pairs),WDL=dict(wdl),games_attempted=len(seen),nodes=nodes,legal_plies=plies,terminations=dict(term),stats=stats,claim_game_counts=dict(claim_game_stats),claim_event_counts=dict(claim_counts),receipt_sha=sha(f/"receipt.json"),keys_count=len(keys),keys_sha=sha(o/"eval-only-orbits.hex"),limitations="100 own-opening pairs at 10k is underpowered, not external Elo or adoption. Missing/incomplete pairs block positive screen. No time trial unless fixed-node independently positive.")
 dump(o/"audit.json",report);print(json.dumps(report))
def main():
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest="cmd",required=True)
 f=sub.add_parser("freeze")
 for k in ("root","quality","out"):f.add_argument("--"+k,required=True)
 for k in ("digest","exclude","prior-ids"):f.add_argument("--"+k,action="append",required=True)
 f.set_defaults(fn=freeze)
 f=sub.add_parser("run")
 for k in ("manifest","manifest-sha","exe","net","out"):f.add_argument("--"+k,required=True)
 f.add_argument("--seconds",type=int,choices=(1200,),default=1200);f.set_defaults(fn=run)
 f=sub.add_parser("audit")
 for k in ("manifest","manifest-sha","run","out"):f.add_argument("--"+k,required=True)
 f.set_defaults(fn=audit)
 a=p.parse_args();a.fn(a)
if __name__=="__main__":main()
