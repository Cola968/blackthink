"""Small independent claimable midgame stability screen: 5 starts, BASE500k/1M,
forced previous 500k best move at1M. 12.5M planned nodes inside existing root cap.
All positions, source GIDs and observed PVs EVAL_ONLY; no Elo/teacher claim.
"""
import argparse,json,pathlib,hashlib,time,collections
import chess,numpy as np
from verify_night_selfplay import orbit,sha,require
from deep_root_instability import query,BASE,NET
SCREEN="88e18d1f908e5a9e92b32a1a45ec38a97cd46a958a5841d9ac6208216cea252e"
CLAIMS="dd12121120445993292c0c8d684f8fa96845ed4a6d7ff16ec6bd001309e616c7"
QUALITY="9bf514bd68948fd9636eb3d97aa5a798493bac916b6f81450515e59af08911a2"
SEED=202612301133
def check(p,h):require(sha(p)==h,"wrong SHA "+str(p))
def pin(xs):
 out=[]
 for v in xs:
  h,n=v.split(":",1);p=pathlib.Path(n).resolve();check(p,h);out.append((h,p))
 return out
def dump(p,x):
 with p.open("x") as f:json.dump(x,f,indent=2,sort_keys=True);f.write("\n")
def read(p):return json.loads(p.read_text())
def stability_root(b):
 npm=sum(len(b.pieces(t,col))*v for t,v in ((2,3),(3,3),(4,5),(5,9)) for col in (True,False))
 return len(b.piece_map())>=10 and npm>=13 and not b.is_game_over(claim_draw=False)
def freeze(a):
 root=pathlib.Path(a.root).resolve()
 sm=pathlib.Path(a.screen);check(sm,SCREEN);m=read(sm);old=set()
 for h,f in m["gid_exclusions"]:
  p=pathlib.Path(f);check(p,h)
  if p.suffix==".json":
   j=read(p)
   if "selected" in j:old.update(x["gid"] for x in j["selected"])
   elif "seeds" in j:old.update(x["source_gid"] for x in j["seeds"])
   else:raise ValueError("unrecognized old manifest")
  else:old.update(int(x) for x in p.read_text().split())
 require(len(old)==2476,"prior GID union mismatch");old.update(x["game_id"] for x in m["starts"]);require(len(old)==2576,"screen GID union mismatch")
 for h,p in pin(a.prior_ids or []):old.update(int(x) for x in p.read_text().split())
 old.add(4200000003)
 # Load exact screen freeze digest and prior exact exclusions + current updated known scope,
 # root-cause suite and completed focal deep matrix; require actual receipt with all queries.
 deep=pathlib.Path(a.deep).resolve();check(deep/"receipt.json",a.deep_sha);dr=read(deep/"receipt.json")
 require(dr["status"]=="EVAL_ONLY_MATRIX_COMPLETE" and dr["queries"]==68,"deep matrix incomplete")
 check(deep/"eval-only-orbits.hex",dr["exclusion_sha"])
 require(dr["actual_nodes"]+12625000<=150000000 and dr["wall_seconds"]<300,"no remaining focal budget")
 ds=pin(a.digest);require(len(ds)>=2,"known digest and UHO required")
 for h,f in m["digest_pins"]:
  p=pathlib.Path(f);check(p,h)
  if h not in [x for x,p0 in ds]:ds.append((h,p))
 arrays=[]
 for h,p in ds:
  require(p.stat().st_size>0 and p.stat().st_size%8==0,"bad digest")
  z=np.memmap(p,dtype="<u8",mode="r");require(np.all(z[1:]>z[:-1]),"unsorted digests");arrays.append(z)
 es=pin(a.exclude);require(es,"latest protected/root-cause exact keys required")
 for h,f in m["exclude_pins"]:
  p=pathlib.Path(f);check(p,h);es.append((h,p))
 es.append((dr["exclusion_sha"],deep/"eval-only-orbits.hex"))
 protected=set()
 for h,p in es:
  for line in p.open():
   k=bytes.fromhex(line.strip());require(len(k)==25,"invalid orbit")
   protected.add(k)
 for x in m["starts"]:protected.add(bytes.fromhex(x["feature_orbit"]))
 def excluded(k):
  if k in protected:return True
  x=np.uint64(int.from_bytes(hashlib.sha256(k).digest()[:8],"little"))
  for d in arrays:
   i=int(np.searchsorted(d,x))
   if i<len(d) and d[i]==x:return True
  return False
 claimp=pathlib.Path(a.claims);check(claimp,CLAIMS);claims={x["gid"]:x for x in map(json.loads,claimp.open())}
 q=pathlib.Path(a.quality);check(q,QUALITY);quality=read(q)
 loc="runs/wave-151/verified/verified.json";rh=quality["receipts"][loc];rp=root/loc;check(rp,rh);r=read(rp);require(r["status"]=="VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY","not verified")
 cand=[];reject=collections.Counter()
 for w in r["workers"]:
  wd=root/"runs/wave-151"/w["path"];wp=wd/"receipt.json";check(wp,w["receipt_sha256"]);wr=read(wp);gp=wd/"games.jsonl";check(gp,wr["ledger_sha256"])
  for line in gp.open():
   g=json.loads(line);gid=g["game_id"];c=claims.get(gid)
   if c is None or gid in old:reject["excluded_gid_or_no_claim"]+=1;continue
   ply=c["first_any"]["ply"];hist=g["prefix"]+[m["uci"] for m in g["search"]]
   b=chess.Board()
   for u in hist[:ply]:b.push(b.parse_uci(u))
   require(b.can_claim_draw(),"source first witness mismatch")
   k=orbit(b)
   if not stability_root(b):reject["not_midgame"]+=1;continue
   if excluded(k):reject["known_protected_start"]+=1;continue
   # Only pre-existing legal witness and material: no selection on later result or search outcome.
   variants=[]
   for flag,mv in sorted(c["first_any"]["witnesses"].items()):
    if mv:
     move=b.parse_uci(mv);bb=b.copy();bb.push(move)
     if "THREEFOLD" in flag:require(bb.is_repetition(3),"bad threefold witness")
     elif "FIFTY" in flag:require(bb.is_fifty_moves(),"bad fifty witness")
     variants.append(mv)
   z=chess.Board()
   for u in hist:z.push(z.parse_uci(u))
   require(z.outcome(claim_draw=False) is not None and z.outcome(claim_draw=False).result()==g["result"],"full source outcome mismatch")
   cand.append(dict(scope="EVAL_ONLY",gid=gid,source_seed=g["seed"],source_budget=g["budget"],ply=ply,history=hist[:ply],full_history=hist,fen=b.fen(en_passant="fen"),orbit=k.hex(),claim_witnesses=c["first_any"]["witnesses"],source_game_ledger_sha=wr["ledger_sha256"],worker_receipt_sha=w["receipt_sha256"]))
 cand.sort(key=lambda c:(int.from_bytes(hashlib.sha256(f"{SEED}:{c['gid']}".encode()).digest()[:8],"big"),c["gid"]))
 chosen=[];seen=set()
 for c in cand:
  if c["orbit"] in seen:continue
  chosen.append(c);seen.add(c["orbit"])
  if len(chosen)==5:break
 require(len(chosen)==5,"sample underfilled; do not broaden post outcome")
 o=pathlib.Path(a.out);o.mkdir(exist_ok=False)
 manifest=dict(schema="G3_CLAIMABLE_MIDGAME_DEEP_FIVE_V1",scope="EVAL_ONLY",selection="first legal claim witness from wave151, >=10 pieces nonpawn material>=13, excludes 2476 previous IDs plus100 screen, other supplied IDs and all known exact/digest starts; hash sorted independent of any outcome",deep_receipt_sha=a.deep_sha,deep_actual_nodes=dr["actual_nodes"],deep_wall_seconds=dr["wall_seconds"],screen_sha=SCREEN,claim_scan_sha=CLAIMS,quality_sha=QUALITY,seed=SEED,eligible=len(cand),rejections=dict(reject),prior_gid_count=len(old),digest_pins=[[h,str(p)] for h,p in ds],exclude_pins=[[h,str(p)] for h,p in es],starts=chosen)
 dump(o/"manifest.json",manifest)
 (o/"eval-only-source-game-ids.txt").write_text("".join(str(c["gid"])+"\n" for c in chosen))
 keys=set()
 for c in chosen:
  b=chess.Board();keys.add(orbit(b).hex())
  for u in c["full_history"]:b.push(b.parse_uci(u));keys.add(orbit(b).hex())
 (o/"eval-only-source-trajectories.hex").write_text("".join(k+"\n" for k in sorted(keys)))
 print(json.dumps({"selected":len(chosen),"candidates":len(cand),"previous_ids":len(old),"manifest_sha":sha(o/"manifest.json"),"source_keys":len(keys)}))
def run(a):
 p=pathlib.Path(a.manifest);check(p,a.manifest_sha);m=read(p);require(m["schema"]=="G3_CLAIMABLE_MIDGAME_DEEP_FIVE_V1" and len(m["starts"])==5,"bad manifest")
 orig=pathlib.Path(a.original).resolve();net=pathlib.Path(a.net).resolve();check(orig,BASE);check(net,NET)
 o=pathlib.Path(a.out);o.mkdir(exist_ok=False);t=time.monotonic();n=0;rows=[]
 keys=set((p.parent/"eval-only-source-trajectories.hex").read_text().splitlines())
 for c in m["starts"]:
  b=chess.Board()
  for u in c["history"]:b.push(b.parse_uci(u))
  require(b.fen(en_passant="fen")==c["fen"] and orbit(b).hex()==c["orbit"] and b.can_claim_draw() and stability_root(b),"start replay")
  results=[]
  for mode,budget in (("free",500000),("free",1000000),("forced500k",1000000)):
   require(n+budget+max(64,budget//100)<=12625000 and m["deep_actual_nodes"]+n+budget+max(64,budget//100)<=150000000 and time.monotonic()-t+m["deep_wall_seconds"]<300,"remaining focal cap")
   move=results[0]["completed"] if mode=="forced500k" else "free"
   q=query(orig,net,c["history"],len(c["history"]),"BASE",move,budget);n+=q["actual_nodes"];keys.update(q["keys"]);results.append(q)
   with (o/"queries.jsonl").open("a") as f:f.write(json.dumps(dict(gid=c["gid"],query=mode,**q),separators=(",",":"))+"\n");f.flush()
  a0,a1,forced=results
  # forced previous *completed* move (score-compatible), not merely newer aborted bestmove.
  rows.append(dict(gid=c["gid"],aligned=[q["aligned"] for q in results],free500k=a0["cp_stm"],free1M=a1["cp_stm"],forced500kbest1M=forced["cp_stm"],free500k_move=a0["completed"],free1M_move=a1["completed"],finite=all(abs(q["cp_stm"])<31744 for q in results),root_cp_delta=a1["cp_stm"]-a0["cp_stm"],forced_delta=forced["cp_stm"]-a0["cp_stm"],forced_vs_free_1M=forced["cp_stm"]-a1["cp_stm"]))
 (o/"eval-only-orbits.hex").write_text("".join(x+"\n" for x in sorted(keys)))
 out=dict(status="EVAL_ONLY_COMPLETE",manifest_sha=a.manifest_sha,queries=15,actual_nodes=n,combined_actual_nodes=n+m["deep_actual_nodes"],wall_seconds=time.monotonic()-t,ledger_sha=sha(o/"queries.jsonl"),exclusion_sha=sha(o/"eval-only-orbits.hex"),exclusion_count=len(keys),rows=rows,limitations="5 claim-enriched independent source histories; same own G3 depth comparator, no truth/Elo/generalization proof. Forced score vs earlier free may differ due search restriction. Do not select or train any label.")
 dump(o/"receipt.json",out);print(json.dumps(out,sort_keys=True))
def main():
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest="cmd",required=True)
 f=sub.add_parser("freeze")
 for k in ("root","screen","claims","quality","deep","deep-sha","out"):f.add_argument("--"+k,required=True)
 f.add_argument("--digest",action="append",required=True);f.add_argument("--exclude",action="append",required=True);f.add_argument("--prior-ids",action="append");f.set_defaults(fn=freeze)
 f=sub.add_parser("run")
 for k in ("manifest","manifest-sha","original","net","out"):f.add_argument("--"+k,required=True)
 f.set_defaults(fn=run)
 a=p.parse_args();a.fn(a)
if __name__=="__main__":main()
