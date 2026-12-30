"""Pinned G3 tactical instability root: no training, EVAL_ONLY, one CPU.
Port separate LMR/NMP/forward-futility/reverse-futility diagnostic toggles.
Five-budget matrices? Three budgets exactly 0.5/1/5M, one toggle at a time.
"""
import argparse,hashlib,json,pathlib,shutil,re,subprocess,time
import chess
from verify_night_selfplay import orbit,sha,require
ZIP="1aa15932104caef11a5272cd9f633f4ba3541a2a839426b3fab52ae58b0c1d06"
PINS={"search.cpp":"8f05125c664ee637434298465e522b6ab5a864a6e1a69b024f6f2c5cb8a0ec9f","search.hpp":"a1b2afcaca793fc979b2c3a34c87bea91dcff627e631ef1de1f2a126c3627737","uci.cpp":"9b7fc61d71bdfd66d890c9ac7463e8c8e205c0947b5e6c80c2bbee6b08a7f53a"}
BASE="2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa";NET="73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1"
LEDGER="4ebec942a64b335e22dc37c4868fc2126ecebe2521141d94a92c249a71a44a1b";ROOTREP="f17a379b3ffa7407bf9bdca7942b3d5b294beb23f41ace7aa759cbbe571ba0f4";TRANS="b31e3060541533cb272e2f5d76afd00fcd790ee7b3edbadf1df3219267f6fea7"
TOGGLES=("DiagDeepNoLmr","DiagDeepNoNmp","DiagDeepNoFwdFutility","DiagDeepNoRfp")
BUDGETS=(500000,1000000,5000000);FORCED=("free","e8h8","e8d8","e8e6")
def check(p,h):require(sha(p)==h,"pin mismatch "+str(p))
def repl(x,a,b):require(x.count(a)==1,"anchor count "+a);return x.replace(a,b)
def dump(p,x):
 with p.open("x") as f:json.dump(x,f,indent=2,sort_keys=True);f.write("\n")
def port(a):
 src=pathlib.Path(a.source).resolve();out=pathlib.Path(a.out).resolve();require(not out.exists() and out!=src and not out.is_relative_to(src),"new isolated source required");check(pathlib.Path(a.zip),ZIP)
 raw={}
 for f,h in PINS.items():
  p=src/"src"/f;check(p,h);raw[f]=p.read_bytes()
 h=raw["search.hpp"].decode().replace("\r\n","\n")
 h=repl(h,"  X(EvalHist, 5, 0, 30)","  X(DiagDeepNoLmr, 0, 0, 1) X(DiagDeepNoNmp, 0, 0, 1) X(DiagDeepNoFwdFutility, 0, 0, 1) X(DiagDeepNoRfp, 0, 0, 1) "+chr(92)+"\n  X(EvalHist, 5, 0, 30)")
 s=raw["search.cpp"].decode().replace("\r\n","\n")
 s=repl(s,"    if (depth >= 2 && moves > 1 + root) {","    if (!params.DiagDeepNoLmr && depth >= 2 && moves > 1 + root) {")
 s=repl(s,"    if (!PV && !prev_null && (cutnode || !params.NmpCut)","    if (!params.DiagDeepNoNmp && !PV && !prev_null && (cutnode || !params.NmpCut)")
 s=repl(s,"        if (!checks && !in_check && d <= 6 && !m.is_promo()) {","        if (!params.DiagDeepNoFwdFutility && !checks && !in_check && d <= 6 && !m.is_promo()) {")
 s=repl(s,"        if (!in_check && !checks && fd <= params.FutDepth) {","        if (!params.DiagDeepNoFwdFutility && !in_check && !checks && fd <= params.FutDepth) {")
 s=repl(s,"    if (!ss->tt_pv && depth <= params.RfpDepth","    if (!params.DiagDeepNoRfp && !ss->tt_pv && depth <= params.RfpDepth")
 def encode(n,x):return x.replace("\n","\r\n").encode() if b"\r\n" in raw[n] else x.encode()
 files={"search.hpp":encode("search.hpp",h),"search.cpp":encode("search.cpp",s)}
 rep={"status":"CHECK_ONLY" if a.check_only else "PATCHED_ISOLATED_SOURCE_ONLY","source_zip":ZIP,"source_files":PINS,"patched_sha256":{k:hashlib.sha256(v).hexdigest() for k,v in files.items()},"toggles":TOGGLES,"limits":"Fwd disables capture and quiet main-search futility only; LMP, SEE, history and QS pruning unchanged. RFP separate. Null and LMR separate."}
 if not a.check_only:
  shutil.copytree(src,out)
  for n,b in files.items():(out/"src"/n).write_bytes(b)
  dump(out/"DEEP-ABLATION-SOURCE-RECEIPT.json",rep)
 print(json.dumps(rep,sort_keys=True))
TELE=re.compile(r"info string ram72 nodes (\d+) score (-?\d+) depth (\d+) completed (\S+) played (\S+) hidden (\d+)")
def board_at(hist,ply):
 b=chess.Board()
 for u in hist[:ply]:b.push(b.parse_uci(u))
 require(b.is_valid() and not b.is_game_over(claim_draw=False),"invalid start")
 return b
def query(exe,net,hist,ply,mode,forced,budget):
 b=board_at(hist,ply);pm=None if forced=="free" else b.parse_uci(forced)
 cmds=["uci","setoption name Threads value 1","setoption name Hash value 64","setoption name OwnBook value false","setoption name EvalFile value "+str(net)]
 if mode!="BASE":
  cmds +=["setoption name "+k+" value "+str(int(mode==k)) for k in TOGGLES]
 cmds +=["isready","ucinewgame","setoption name Clear Hash","isready","position startpos moves "+" ".join(hist[:ply])]
 go="go nodes "+str(budget)+(" searchmoves "+forced if pm else "")
 p=subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=1,text=True)
 def send(s):p.stdin.write(s+"\n");p.stdin.flush()
 lines=[]
 def until(pred):
  for ln in p.stdout:
   l=ln.rstrip("\r\n");lines.append(l)
   if pred(l):return l
  raise RuntimeError("engine exited prematurely")
 try:
  send(cmds[0]);until(lambda l:l=="uciok")
  if mode!="BASE":
   for k in TOGGLES:require("option name "+k+" type spin default 0 min 0 max 1" in lines,"missing default-off flag "+k)
  for c in cmds[1:]:
   send(c)
   if c=="isready":until(lambda l:l=="readyok")
  require(not any("EvalFile rejected" in l for l in lines),"NNUE fallback")
  t=time.monotonic();send(go);bm=until(lambda l:l.startswith("bestmove "));elapsed=time.monotonic()-t
  tt=[TELE.fullmatch(l) for l in lines if l.startswith("info string ram72 ")]
  require(len(tt)==1 and tt[0] is not None,"missing telemetry")
  n,cp,d,completed,played,hidden=tt[0].groups();n,cp,d,hidden=map(int,(n,cp,d,hidden))
  require(hidden==768 and 0<n<=budget+max(64,budget//100),"bad nodes/NNUE")
  require(played==bm.split()[1] and b.parse_uci(played) in b.legal_moves and (pm is None or played==forced),"illegal or wrong forced move")
  pvs=[];keys={orbit(b).hex()};completed_pv=None
  for l in lines:
   if not l.startswith("info depth ") or " pv " not in l:continue
   pre,pv=l.split(" pv ",1);v=pv.split();q=b.copy()
   for u in v:q.push(q.parse_uci(u));keys.add(orbit(q).hex())
   pvs.append({"info":pre,"pv":v,"completed_iter":" seldepth " in pre})
   if " seldepth " in pre:completed_pv=v
  require(completed_pv and completed_pv[0]==completed,"completed score PV mismatch")
  q=b.copy();q.push(q.parse_uci(played));keys.add(orbit(q).hex())
  send("quit");p.wait(timeout=10);require(p.returncode==0,"engine exit")
  return dict(ply=ply,mode=mode,forced=forced,budget=budget,actual_nodes=n,cp_stm=cp,white_cp=cp if b.turn else -cp,depth=d,completed=completed,played=played,aligned=completed==played,completed_pv=completed_pv,all_pvs=pvs,elapsed=elapsed,keys=sorted(keys),raw_uci=lines)
 finally:
  if p.poll() is None:p.kill();p.wait()
def run(a):
 for p,h in ((a.original,BASE),(a.net,NET),(a.game_ledger,LEDGER),(a.root_report,ROOTREP),(a.transition,TRANS),(a.ablated,a.ablated_sha)):check(pathlib.Path(p),h)
 g=next(json.loads(l) for l in pathlib.Path(a.game_ledger).open() if json.loads(l)["game_id"]==4200000003)
 require(g["initial_fen"]==chess.STARTING_FEN,"not standard start");hist=g["prefix"]+[m["uci"] for m in g["search"]]
 rr=json.loads(pathlib.Path(a.root_report).read_text());require(rr["root_history"]==hist[:81] and rr["game_id"]==g["game_id"],"root history mismatch")
 b=board_at(hist,81);require(b.fen()=="4q3/1p4k1/2b2np1/1p1pN1b1/3Pn3/2P3P1/1P2Q1BP/4R1K1 b - - 26 41" and b.can_claim_threefold_repetition(),"root mismatch")
 q=b.copy();q.push(q.parse_uci("e8e6"));require(q.is_repetition(3),"claim move not verified")
 zz=chess.Board();keys={orbit(zz).hex()}
 for u in hist:zz.push(zz.parse_uci(u));keys.add(orbit(zz).hex())
 require(zz.outcome(claim_draw=False) and zz.outcome(claim_draw=False).result()==g["result"],"full original replay mismatch")
 plan=[]
 # All modes full-history; baseline 12, 4 single toggles 48 =130M nodes nominal.
 for mode in ("BASE",)+TOGGLES:
  for n in BUDGETS:
   for move in FORCED:plan.append((81,mode,move,n))
 # Independent exact OFF parity on same 500k baseline free and suspect forced move.
 for move in ("free","e8h8"):plan.append((81,"OFF",move,500000))
 # Later replay compare actual bad candidate and best alternative at same node depths.
 for n in (500000,1000000):
  for move in ("free","e7f7","e4c6"):plan.append((153,"BASE",move,n))
 # Parity first, then base/ablation block. Stage1 excludes any old <=200k repeated jobs.
 plan=[x for x in plan if x[1]=="OFF" or (x[1]=="BASE" and x[0]==81 and x[2] in ("free","e8h8") and x[3]==500000)]+[x for x in plan if not (x[1]=="OFF" or (x[1]=="BASE" and x[0]==81 and x[2] in ("free","e8h8") and x[3]==500000))]
 o=pathlib.Path(a.out);o.mkdir(exist_ok=False);dump(o/"manifest.json",dict(scope="EVAL_ONLY",original_sha=BASE,ablation_sha=a.ablated_sha,network_sha=NET,source_game_sha=LEDGER,root_report_sha=ROOTREP,transition_sha=TRANS,gid=g["game_id"],history=hist,plan=plan,node_cap=150000000,wall_cap_seconds=300,score="STM and White; own G3 not oracle; all cold engines"))
 actual=0;rows=[];start=time.monotonic();parity={}
 for ply,mode,m,n in plan:
  require(actual+n+max(64,n//100)<=150000000 and time.monotonic()-start<300,"hard limit")
  q=query(pathlib.Path(a.original if mode=="BASE" else a.ablated).resolve(),pathlib.Path(a.net).resolve(),hist,ply,mode,m,n)
  actual+=q["actual_nodes"];keys.update(q.pop("keys"))
  with (o/"queries.jsonl").open("a") as f:f.write(json.dumps(q,separators=(",",":"))+"\n");f.flush()
  rows.append(q)
  if ply==81 and m in ("free","e8h8") and n==500000 and mode in ("BASE","OFF"):
   sig=tuple(q[k] if k!="completed_pv" else tuple(q[k]) for k in ("actual_nodes","cp_stm","depth","completed","played","completed_pv"))
   parity[(mode,m)]=sig
   if mode=="OFF":require(sig==parity[("BASE",m)],"OFF parity failure")
  print("RESULT",ply,mode,m,n,q["actual_nodes"],q["cp_stm"],q["white_cp"],q["played"],q["depth"],q["aligned"],flush=True)
 require(len(rows)==len(plan),"incomplete matrix")
 (o/"eval-only-orbits.hex").write_text("".join(k+"\n" for k in sorted(keys)))
 out=dict(status="EVAL_ONLY_MATRIX_COMPLETE",queries=len(rows),actual_nodes=actual,wall_seconds=time.monotonic()-start,manifest_sha=sha(o/"manifest.json"),ledger_sha=sha(o/"queries.jsonl"),exclusion_sha=sha(o/"eval-only-orbits.hex"),exclusion_count=len(keys),source_gid=g["game_id"],off_parity=2,results=[{k:v for k,v in z.items() if k not in ("all_pvs","raw_uci")} for z in rows],limitations="same own network and cold search only; no Elo, no training or production adoption. Ablation changes search tree, not proof of causal winning line.")
 dump(o/"receipt.json",out);print(json.dumps({k:v for k,v in out.items() if k!="results"},sort_keys=True))
def main():
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest="cmd",required=True)
 f=sub.add_parser("port")
 for k in ("source","zip","out"):f.add_argument("--"+k,required=True)
 f.add_argument("--check-only",action="store_true");f.set_defaults(fn=port)
 f=sub.add_parser("run")
 for k in ("original","ablated","ablated-sha","net","game-ledger","root-report","transition","out"):f.add_argument("--"+k,required=True)
 f.set_defaults(fn=run)
 a=p.parse_args();a.fn(a)
if __name__=="__main__":main()
