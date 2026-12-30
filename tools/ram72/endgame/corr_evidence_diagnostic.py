"""Raw UCI parity + fixed-node CorrEvidence diagnostics, EVAL_ONLY, no training or games.
Produces evidence only if engine, net, fresh manifest pinned and all queries complete.
Run with taskset on sole assigned CPU. No shell, no network, no local machine.
"""
import argparse,collections,hashlib,json,pathlib,re,subprocess,time
import chess
from verify_night_selfplay import orbit,sha,require
TELE=re.compile(r"info string ram72 nodes (\d+) score (-?\d+) depth (\d+) completed (\S+) played (\S+) hidden (\d+)")
DIAG=re.compile(r"info string corr_evidence (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (-?\d+) (\d+) (\d+)")
# All 8 synthetic positions legal and nonterminal; no claim independent holdout until exclusion.
SYN=(("std",None,[]),("ruy",None,["e2e4","e7e5","g1f3","b8c6","f1b5","a7a6","b5a4","g8f6"]),
     ("enpassant","4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2",[]),
     ("promotion","4k3/P7/8/8/8/8/8/4K3 w - - 0 1",[]),
     ("kbnk","4k3/8/8/8/8/8/4BN2/4K3 w - - 0 1",[]),
     ("rook_pawn","8/8/2k5/r7/4P3/4K3/7R/8 w - - 0 1",[]),
     ("opposition","8/8/4k3/8/4K3/4P3/8/8 w - - 0 1",[]),
     ("check","4k3/8/8/8/8/8/4R3/4K3 b - - 0 1",[]))
def pinned(p,h):require(sha(p)==h,"pin mismatch "+str(p))
def buildboard(fen,moves):
 b=chess.Board(fen) if fen else chess.Board()
 require(b.is_valid(),"invalid board")
 for u in moves:b.push(b.parse_uci(u))
 require(not b.is_game_over(claim_draw=False),"terminal start")
 return b
class Engine:
 def __init__(self,path,net,patch,evidence,diag):
  self.p=subprocess.Popen([str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
  self.patch=patch;self.evidence=evidence;self.diag=diag
  self.send("uci");lines=self.until(lambda l:l=="uciok")
  for n in ("Hash","Threads","EvalFile","OwnBook"):require(any(l.startswith("option name "+n+" type") for l in lines),"missing UCI "+n)
  if patch:
   for n in ("CorrEvidence","CorrEvidenceDiag"):require("option name "+n+" type spin default 0 min 0 max 1" in lines,"bad default-off declaration "+n)
  self.send("setoption name Threads value 1")
  self.send("setoption name Hash value 64")
  self.send("setoption name OwnBook value false")
  self.send("setoption name EvalFile value "+str(net))
  if patch:
   self.send("setoption name CorrEvidence value "+str(evidence))
   self.send("setoption name CorrEvidenceDiag value "+str(diag))
  self.send("isready");ready=self.until(lambda l:l=="readyok")
  require(not any("rejected" in l or "classical evaluation" in l for l in ready),"net rejected/fallback")
 def send(self,s):self.p.stdin.write(s+"\n");self.p.stdin.flush()
 def until(self,done):
  out=[]
  # Outer invocation uses a bounded OS timeout; if engine hangs, fail entire receipt.
  for l in self.p.stdout:
   l=l.rstrip("\r\n");out.append(l)
   if done(l):return out
  raise RuntimeError("engine exited before protocol completion")
 def close(self):
  if self.p.poll() is None:
   try:self.send("quit");self.p.wait(timeout=5)
   except Exception:self.p.kill();self.p.wait()
  require(self.p.returncode==0,"engine nonzero exit")
 def query(self,fen,hist,depth):
  b=buildboard(fen,hist);self.send("ucinewgame");self.send("setoption name Clear Hash");self.send("isready");self.until(lambda l:l=="readyok")
  self.send("position "+("fen "+fen if fen else "startpos")+(" moves "+" ".join(hist) if hist else ""))
  t=time.monotonic();self.send("go nodes "+str(depth));lines=self.until(lambda l:l.startswith("bestmove "))
  elapsed=time.monotonic()-t
  final=[TELE.fullmatch(l) for l in lines if l.startswith("info string ram72 ")]
  require(len(final)==1 and final[0] is not None,"missing/invalid telemetry")
  n,cp,d,completed,played,hidden=final[0].groups();n,cp,d,hidden=map(int,(n,cp,d,hidden))
  require(hidden==768 and 0<n<=depth+max(64,depth//100),"bad net or node count")
  require(played==lines[-1].split()[1] and b.parse_uci(played) in b.legal_moves,"illegal bestmove")
  # completed iteration only (seldepth); preserve exact UCI score and PV, compare across binaries.
  it=[l for l in lines if l.startswith("info depth ") and " seldepth " in l and " pv " in l]
  require(it,"missing completed iteration")
  pre,pvpart=it[-1].split(" pv ",1);pv=pvpart.split();require(pv and pv[0]==completed,"completed-PV mismatch")
  pvb=b.copy();pvkeys={orbit(b).hex()}
  for u in pv:pvb.push(pvb.parse_uci(u));pvkeys.add(orbit(pvb).hex())
  bb=b.copy();bb.push(bb.parse_uci(played));pvkeys.add(orbit(bb).hex())
  counters=[];seen=set()
  for l in lines:
   if not l.startswith("info string corr_evidence "):continue
   m=DIAG.fullmatch(l);require(m is not None,"bad diag")
   r,ph,bo,cl,de,eligible,applied,ab,signed,pos,neg=map(int,m.groups())
   key=(r,ph,bo,cl,de);require(key not in seen and 0<=r<=4 and 0<=ph<=2 and 1<=bo<=3 and 0<=cl<=2 and 0<=de<=2,"bad diag bin")
   seen.add(key);require(eligible>0 and pos+neg<=eligible and ab>=abs(signed) and applied==(eligible if not self.evidence or r in (1,2) else 0),"counter gate mismatch")
   counters.append(dict(reason=r,phase=ph,bound=bo,clock=cl,depth=de,eligible=eligible,applied=applied,abs_residual=ab,signed_residual=signed,positive=pos,negative=neg))
  require(self.diag or not counters,"diagnostic flag OFF emitted counters")
  score_fields=pre.split(" score ",1)[1].split()[:2]
  return dict(nodes=n,cp=cp,depth=d,completed=completed,played=played,pv=pv,score_fields=score_fields,seconds=elapsed,orbit=orbit(b).hex(),pv_orbits=sorted(pvkeys),counters=counters)
def signature(q):return tuple(q[k] if k!="pv" and k!="score_fields" else tuple(q[k]) for k in ("nodes","cp","depth","completed","played","pv","score_fields"))
def write(p,x):
 with p.open("x") as f:json.dump(x,f,indent=2,sort_keys=True);f.write("\n")
def main():
 p=argparse.ArgumentParser()
 for k in ("baseline","baseline-sha","patched","patched-sha","net","net-sha","out"):p.add_argument("--"+k,required=True)
 p.add_argument("--mode",choices=("parity","diag"),required=True);p.add_argument("--manifest");p.add_argument("--manifest-sha")
 p.add_argument("--node-cap",type=int,required=True);p.add_argument("--wall-limit",type=float,required=True)
 a=p.parse_args();paths={k:pathlib.Path(getattr(a,k)).resolve() for k in ("baseline","patched","net")}
 for k,v in paths.items():pinned(v,getattr(a,k+"_sha"))
 require(a.baseline_sha=="2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa" and a.net_sha=="73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1","not G3-E04 pinned baseline/net")
 o=pathlib.Path(a.out);o.mkdir(exist_ok=False)
 if a.mode=="parity":
  starts=[dict(id=name,fen=fen,history=hist) for name,fen,hist in SYN]
  configs=(("base",0,0),("patch",0,0),("patch",0,1));budgets=(5000,20000)
 else:
  mf=pathlib.Path(a.manifest);pinned(mf,a.manifest_sha);m=json.loads(mf.read_text())
  require(m["schema"]=="OP3700_CORR_EVAL_V1" and len(m["starts"])==128 and m["per_class"]==16,"wrong frozen scope")
  require(len({x["game_id"] for x in m["starts"]})==128 and len({x["feature_orbit"] for x in m["starts"]})==128,"duplicate starts")
  starts=[]
  for x in m["starts"]:
   b=buildboard(None,x["history"]);require(b.fen(en_passant="fen")==x["fen"] and orbit(b).hex()==x["feature_orbit"],"frozen history parity")
   starts.append(dict(id=x["game_id"],fen=None,history=x["history"]))
  configs=(("patch",0,1),("patch",1,1));budgets=(20000,100000)
 meta=dict(mode=a.mode,scope="EVAL_ONLY",manifest_sha256=a.manifest_sha,baseline_sha256=a.baseline_sha,patched_sha256=a.patched_sha,net_sha256=a.net_sha,source_sha256=sha(__file__),configs=configs,budgets=budgets,num_starts=len(starts),threads=1,hash_mb=64)
 write(o/"meta.json",meta)
 engines={};start=time.monotonic();actual=0;count=0;allkeys=set();summary=collections.defaultdict(lambda:collections.Counter())
 try:
  for key in configs:engines[key]=Engine(paths["baseline" if key[0]=="base" else "patched"],paths["net"],key[0]=="patch",key[1],key[2])
  for x in starts:
   for budget in budgets:
    result={}
    for key in configs:
     require(time.monotonic()-start<a.wall_limit and actual+budget+max(64,budget//100)<=a.node_cap,"cap reached")
     q=engines[key].query(x["fen"],x["history"],budget);actual+=q["nodes"];result[str(key)]=q
     allkeys.update(q["pv_orbits"])
     for row in q["counters"]:
      sk=str((key,row["reason"],row["phase"],row["bound"],row["clock"],row["depth"]))
      summary[sk].update({k:row[k] for k in ("eligible","applied","abs_residual","signed_residual","positive","negative")})
    if a.mode=="parity":require(len({signature(q) for q in result.values()})==1,"OFF parity failure")
    with (o/"queries.jsonl").open("a") as f:f.write(json.dumps(dict(id=x["id"],budget=budget,results=result),sort_keys=True)+"\n");f.flush()
    count+=1
 finally:
  for e in engines.values():e.close()
 require(count==len(starts)*len(budgets),"incomplete queries")
 (o/"eval-only-orbits.hex").write_text("".join(k+"\n" for k in sorted(allkeys)))
 # Exact aggregated old eligible/actual applied by reason + phase/bound/clock/depth.
 totals={}
 for config in configs:
  sums=collections.Counter()
  for k,row in summary.items():
   if k.startswith("("+str(config)+","):
    sums["eligible"]+=row["eligible"];sums["applied"]+=row["applied"];sums["abs_residual"]+=row["abs_residual"]
  totals[str(config)]=dict(sums)
 # OFF counterfactual suppressed reasons: none, tactical, synthetic. Track separate reason bins.
 off=[]
 for k,row in summary.items():
  if k.startswith("(('patch', 0, 1),"): 
   import ast
   _,reason,ph,bo,cl,de=ast.literal_eval(k)
   if reason not in (1,2):off.append(row)
 eligible=totals.get(str(("patch",0,1)),{}).get("eligible",0)
 suppressed=sum(x["eligible"] for x in off);abs_sum=sum(x["abs_residual"] for x in off)
 receipt=dict(meta,status="EVAL_ONLY_COMPLETE",queries=count*len(configs),actual_nodes=actual,wall_seconds=time.monotonic()-start,queries_sha256=sha(o/"queries.jsonl"),exclusion_sha256=sha(o/"eval-only-orbits.hex"),exclusion_count=len(allkeys),by_bin={k:dict(v) for k,v in summary.items()},totals=totals,off_counterfactual_suppressed=suppressed,off_counterfactual_fraction=suppressed/eligible if eligible else None,off_counterfactual_mean_abs_residual=abs_sum/suppressed if suppressed else None,limits="Fixed-node diagnostic only; not Elo nor adoption. Diag counters affect wall performance; benchmark uninstrumented separate.")
 write(o/"receipt.json",receipt);print(json.dumps({k:v for k,v in receipt.items() if k!="by_bin"},sort_keys=True))
if __name__=="__main__":main()
