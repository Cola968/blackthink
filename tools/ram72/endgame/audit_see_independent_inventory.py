"""Independent legal all-target SEE minimax oracle, frozen inventory, no search.
Persist all visited EVAL_ONLY orbits BEFORE querying same-build binaries.
Usage: --inventory DIR --out DIR --seconds 360. Use taskset on approved CPU.
"""
import argparse,collections,hashlib,json,pathlib,subprocess,time
import chess
from verify_night_selfplay import orbit,sha
ROOT=pathlib.Path("blackthink-audit/ram72/calibration/failure-screen-20261230/see-promotion-fix")
BASE=ROOT/"blackthink-see-base"; FIX=ROOT/"blackthink-see-promo"
B_SHA="51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f"
F_SHA="11b4ce0416d849d5b41d340e0888a9f19c30b930ab1ed0b519e0eae1a64d2142"
I_SHA="62d45ebc98780763663065c97192b891f03d255c0978bf290908174a90509e8a"
K_SHA="f69ff463429d4cd3e7e48735bc6b765663a8fb5cbed930172bb1527f60903c1a"
VAL={1:100,2:310,3:330,4:500,5:950,6:20000}
TH=sorted(set([-20000,-3000,-1000,-500,-400,-328,-246,-164,-82,-50,-14,0,1,50,100,200,300,400,500,950,20000]))
def gain(b,m):
 if b.is_en_passant(m): v=100
 elif b.is_capture(m):
  pc=b.piece_type_at(m.to_square); assert pc in VAL and pc!=6
  v=VAL[pc]
 else:v=0
 return v+(VAL[m.promotion]-100 if m.promotion else 0)
def ref(b,target,keys,telemetry):
 # No LVA assumption, no score/lower-bound pruning. A stop is always permitted
 # in static-exchange convention, even if a real checked side must evade.
 keys.add(orbit(b));telemetry["nodes"]+=1
 replies=sorted(b.generate_legal_captures(to_mask=chess.BB_SQUARES[target]),key=lambda m:m.uci())
 best=0
 for m in replies:
  g=gain(b,m);telemetry["recursive_captures"]+=1
  if m.promotion:telemetry["recursive_promotion_"+chess.piece_symbol(m.promotion)]+=1
  b.push(m)
  try: score=g-ref(b,target,keys,telemetry)
  finally:b.pop()
  best=max(best,score)
 return best
def oracle(b,m,keys,telemetry):
 g=gain(b,m); b.push(m)
 try:return g-ref(b,m.to_square,keys,telemetry)
 finally:b.pop()
def get(exe,batch):
 cmd="".join("position fen "+r["fen"]+"\nsee "+r["move"]+"\n" for r in batch)+"quit\n"
 p=subprocess.run([str(exe.resolve())],input=cmd,text=True,capture_output=True,timeout=45,check=True)
 result=[v.split()[-1] for v in p.stdout.splitlines() if v.startswith("info string see ")]
 assert len(result)==len(batch),(exe,len(result),len(batch),p.stderr[-300:])
 assert all(x.lstrip("-").isdigit() for x in result),(exe,"illegal or malformed response")
 return list(map(int,result))
def counts(c,r):
 o,n,ref=r["baseline"],r["fix"],r["oracle"]
 c["n"]+=1;c["baseline_mismatch"]+=o!=ref;c["fix_mismatch"]+=n!=ref;c["changed"]+=o!=n
 c["improved_abs"]+=abs(n-ref)<abs(o-ref);c["worsened_abs"]+=abs(n-ref)>abs(o-ref)
 c["baseline_abs_sum"]+=abs(o-ref);c["fix_abs_sum"]+=abs(n-ref)
 c["baseline_sentinel"]+=abs(o)==20000;c["fix_sentinel"]+=abs(n)==20000
 c["baseline_wrong_to_right"]+=(o!=ref and n==ref);c["baseline_right_to_wrong"]+=(o==ref and n!=ref)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--inventory",type=pathlib.Path,required=True);ap.add_argument("--out",type=pathlib.Path,required=True);ap.add_argument("--seconds",type=int,default=360);a=ap.parse_args()
 t0=time.monotonic(); deadline=t0+a.seconds
 f=a.inventory/"inventory.jsonl"; k=a.inventory/"eval-only-orbits.hex"
 assert sha(f)==I_SHA and sha(k)==K_SHA and sha(BASE)==B_SHA and sha(FIX)==F_SHA
 roots=[json.loads(l) for l in f.open()];assert len(roots)==7640
 assert sum(len(r["rows"]) for r in roots)==20002
 # Fixed order predeclared: inventory sorted game, ply and move; if wall limit,
 # exact prefix only. Buffer 96 roots at a time; save keys before engine queries.
 a.out.mkdir(exist_ok=False,parents=True)
 keys_all={bytes.fromhex(l.strip()) for l in k.open()};telemetry=collections.Counter()
 # root input already entirely protected, now capture all actual explored keys
 with (a.out/"eval-only-visited-journal.hex").open("w") as kj,(a.out/"comparison.jsonl").open("w") as out:
  for key in sorted(keys_all):kj.write(key.hex()+"\n")
  kj.flush()
  aggregate=collections.Counter(); bytag=collections.defaultdict(collections.Counter); groups=collections.defaultdict(set)
  threshold={str(t):collections.Counter() for t in TH}; changed=[]; sentinel=[]; roots_completed=0;processed=0;batch_id=0
  reason="complete"
  for ix in range(0,len(roots),96):
   if time.monotonic()>=deadline-50:reason="wall_limit_before_batch";break
   batch=[];newkeys=set()
   for r in roots[ix:ix+96]:
    b=chess.Board()
    for u in r["history"]:b.push(b.parse_uci(u))
    assert b.fen()==r["fen"] and orbit(b).hex()==r["key"]
    for row in r["rows"]:
     m=b.parse_uci(row["move"]);assert m in b.legal_moves
     v=oracle(b,m,newkeys,telemetry)
     batch.append(dict(key=r["key"],gid=r["gid"],game=r["game"],ply=r["ply"],fen=r["fen"],move=row["move"],tags=row["tags"],phase=r["phase"],oracle=v))
    assert b.fen()==r["fen"]
   fresh=newkeys-keys_all
   for key in sorted(fresh):kj.write(key.hex()+"\n")
   kj.flush();keys_all.update(fresh)
   # On any engine error the keys of that batch are already persisted. Fail closed.
   try:o=get(BASE,batch);n=get(FIX,batch)
   except Exception as e:reason="comparison_error:"+str(e)[:200];break
   for r,x,y in zip(batch,o,n):
    r["baseline"]=x;r["fix"]=y
    out.write(json.dumps(r,sort_keys=True,separators=(",",":"))+"\n")
    counts(aggregate,r)
    for tag in r["tags"]+["phase_"+r["phase"]]:
     counts(bytag[tag],r);groups[tag].add(r["gid"])
    for t in TH:
     oracle_ge=r["oracle"]>=t;ct=threshold[str(t)]
     for field,v in [("baseline",x),("fix",y)]:
      ct[field+"_fn"]+=oracle_ge and v<t;ct[field+"_fp"]+=not oracle_ge and v>=t
    if x!=y:changed.append({k:r[k] for k in ("key","gid","ply","move","tags","oracle","baseline","fix")})
    if abs(x)==20000 or abs(y)==20000:sentinel.append({k:r[k] for k in ("key","gid","ply","move","tags","oracle","baseline","fix")})
   out.flush();processed+=len(batch);roots_completed+=len(roots[ix:ix+96]);batch_id+=1
   if batch_id%5==0:print(json.dumps(dict(batch=batch_id,processed=processed,roots=roots_completed,keys=len(keys_all),elapsed=time.monotonic()-t0)),flush=True)
 keyfile=a.out/"eval-only-orbits.hex";keyfile.write_text("".join(x.hex()+"\n" for x in sorted(keys_all)))
 report=dict(status=reason,expected_moves=20002,expected_roots=7640,processed_moves=processed,processed_roots=roots_completed,wall_seconds=time.monotonic()-t0,baseline_sha=B_SHA,fix_sha=F_SHA,inventory_sha=I_SHA,baseline_key_sha=K_SHA,visited_orbits=len(keys_all),new_visited_orbits=len(keys_all)-7640,visited_key_sha=sha(keyfile),comparison_sha=sha(a.out/"comparison.jsonl"),telemetry=dict(telemetry),aggregate=dict(aggregate),by_tag={t:dict(v,distinct_games=len(groups[t])) for t,v in sorted(bytag.items())},threshold_surrogates={t:dict(c) for t,c in threshold.items()},changed=changed,sentinel=sentinel,limitations="Legal target-square minimax optional stop, no mate/game-result/non-target tactical search. Exact values can differ from intentionally approximate LVA and pin handling; not every discrepancy is a proven bug. Threshold crossings derived from see_value output, not direct see_ge calls; dynamic history/ProbCut thresholds not reconstructed. Non-random stratified G3 game sample, clustered by game; no Elo or training conclusion. Every actual explored board orbit and all frozen root orbits archived.")
 (a.out/"receipt.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
 print(json.dumps({k:v for k,v in report.items() if k not in ("changed","sentinel","by_tag","threshold_surrogates")},sort_keys=True),flush=True)
if __name__=="__main__":main()
