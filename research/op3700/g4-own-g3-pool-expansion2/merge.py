"""Merge the two predeclared own-generated prefix tranches, no source changes."""
import argparse,pathlib,json,hashlib,collections
from verify_night_selfplay import sha,orbit
import chess,numpy as np
def hit(arr,key):
 d=int.from_bytes(hashlib.sha256(key).digest()[:8],"little");i=int(np.searchsorted(arr,np.uint64(d)));return i<len(arr) and int(arr[i])==d
def main():
 p=argparse.ArgumentParser();p.add_argument("--tranche",action="append",required=True);p.add_argument("--union",required=True,type=pathlib.Path);p.add_argument("--union-sha",required=True);p.add_argument("--out",required=True,type=pathlib.Path);p.add_argument("--extra",required=True,type=pathlib.Path);p.add_argument("--extra-sha",required=True);p.add_argument("--prereq",required=True,type=pathlib.Path);p.add_argument("--prereq-sha",required=True);a=p.parse_args()
 assert len(a.tranche)==2 and not a.out.exists() and sha(a.union)==a.union_sha and sha(a.extra)==a.extra_sha and sha(a.prereq)==a.prereq_sha
 prereq=json.loads(a.prereq.read_text());assert prereq['known_digest_sha']==a.union_sha and prereq['extra_exclusion_sha']==a.extra_sha
 extras={bytes.fromhex(x)for x in a.extra.read_text().splitlines()}
 arr=np.memmap(a.union,dtype="<u8",mode="r");rs=[];rows=[]
 for arg in a.tranche:
  folder,h=arg.rsplit("::",1);f=pathlib.Path(folder);r=f/"receipt.json";assert sha(r)==h
  x=json.loads(r.read_text());assert x["status"] in ("BLOCK_UNDERFILLED_OWN_G3_POOL","OWN_G3_MID_PREFIX_POOL_QUARANTINE_ONLY_NO_TRAINING") and x["source_kind"]=="OWN_G3_NEAR_BEST_PREFIX_GENERATION" and x["known_digest_sha"]==a.union_sha and x["extra_source_exclusion_sha"]==a.extra_sha and x["attempts"]==1800 and x["actual_native_nodes"]<=150000000
  assert sha(f/"pool.jsonl")==x["pool_sha"];data=[json.loads(l)for l in (f/"pool.jsonl").open()];assert len(data)==x["pool_count"]
  assert all(r["source_kind"]==x["source_kind"] for r in data);rs.append(dict(receipt_sha=h,**x));rows.extend(data)
 assert len({r["gid"]for r in rows})==len(rows) and len({r["original_seed"]for r in rows})==len(rows)
 ans=[];keys=set();openings=set()
 for r in sorted(rows,key=lambda x:hashlib.sha256(("G4-OWN-PREFIX-20261230:"+str(x["original_seed"])).encode()).hexdigest()):
  h=r["prefix"];b=chess.Board()
  for i,u in enumerate(h,1):
   assert b.outcome(claim_draw=False)is None;b.push(b.parse_uci(u))
   if i>=12:assert not hit(arr,orbit(b)) and orbit(b) not in extras
  assert len(h)==r["ply"] and 16<=len(h)<=20 and b.fen()==r["fen"] and orbit(b).hex()==r["feature_orbit"] and abs(r["own_root_cp"])<=150
  k=r["feature_orbit"];opening=tuple(h[:16])
  if k not in keys and opening not in openings:keys.add(k);openings.add(opening);ans.append(r)
 a.out.mkdir();fp=a.out/"pool.jsonl";fp.write_text("".join(json.dumps(r,sort_keys=True,separators=(",",":"))+"\n"for r in ans))
 r=dict(status="OWN_G3_MID_PREFIX_POOL_QUARANTINE_ONLY_NO_TRAINING"if len(ans)>=1024 else"BLOCK_UNDERFILLED_OWN_G3_POOL",source_kind="OWN_G3_NEAR_BEST_PREFIX_GENERATION",known_digest_sha=a.union_sha,extra_source_exclusion_sha=a.extra_sha,prereq_receipt_sha=a.prereq_sha,prior_pool_receipt_sha=prereq['prior_production_pool_receipt_sha'],prior_full_pool_receipt_sha=prereq['prior_full_pool_receipt_sha'],prior_source_path_sha=prereq['prior_source_path_sha'],new_eval_key_sha=prereq['new_eval_key_sha'],pool_sha=sha(fp),pool_count=len(ans),source_gid_count=len(ans),root_orbits=len(keys),unique_first16_openings=len(openings),duplicate_across_tranches=len(rows)-len(ans),engine_sha=rs[0]["engine_sha"],net_sha=rs[0]["net_sha"],attempts=sum(x["attempts"]for x in rs),actual_native_nodes=sum(x["actual_native_nodes"]for x in rs),tranches=rs,ply_distribution=dict(collections.Counter(v["ply"]for v in ans)),limitations="Own G3 low-budget controlled near-best source, not opening optimality/strength proof. No source positions emitted as label rows; whole known-protected path exclusion from ply12. Synthetic provenance IDs are not V2 source GIDs. Novel relative to prior pool entire ply>=12 paths; old source keys separately excluded, not EVAL_ONLY. No training release.")
 (a.out/"receipt.json").write_text(json.dumps(r,sort_keys=True,indent=2)+"\n");print(json.dumps({k:v for k,v in r.items()if k!="tranches"},sort_keys=True))
if __name__=="__main__":main()

