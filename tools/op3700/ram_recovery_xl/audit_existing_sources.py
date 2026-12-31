import os, json, hashlib, collections, pathlib, time
import chess, numpy as np
from verify_night_selfplay import orbit, phase, sha
N=pathlib.Path("blackthink-audit/ram72/night")
O=N/"teacherxl-root-source-audit-20261231"
U=N/"g4-final-interrupted-delivery-known-20261231/known-all-digests.u64"
G=N/"g4-mid-interrupted-prefix-evidence-20261231/final-combined-held-gids.txt"
assert sha(U)=="678e1fe93b6359184d1430ec1bd9bfc61ec57285d0baee45c7fc29229c8ad01c"
assert sha(G)=="75869b50a5d15669b6457c7f932bfd42b465daa4ee20bad9bffc9476391d72e6"
union=np.memmap(U,dtype="<u8",mode="r"); assert len(union)==30402930 and np.all(union[1:]>union[:-1])
held={int(x) for x in G.read_text().splitlines()};assert len(held)==4237
def hit(k):
 d=np.uint64(int.from_bytes(hashlib.sha256(k).digest()[:8],"little")); i=np.searchsorted(union,d); return i<len(union) and union[i]==d
files=sorted(set(p for top in N.glob("g4-own-g3-sensible-pool*") if top.is_dir() for p in top.rglob("pool.jsonl"))|set((N/"g4-mid-prefix-pool-smoke-20261230").rglob("pool.jsonl")))
seen={}; infos=[]; t=time.monotonic()
for p in files:
 rows=[json.loads(s) for s in p.open()]; s=collections.Counter(); ph=collections.Counter()
 rec=p.parent/"receipt.json"; r=json.loads(rec.read_text()) if rec.exists() else {}
 h=sha(p); assert r.get("pool_sha",h)==h
 for q in rows:
  k=(q["gid"],tuple(q["prefix"]))
  if k not in seen:
   b=chess.Board(); path=False
   for ply,uci in enumerate(q["prefix"],1):
    assert not b.is_game_over(claim_draw=False)
    b.push(b.parse_uci(uci))
    if ply>=12: path |= bool(hit(orbit(b)))
   assert b.fen()==q["fen"] and orbit(b).hex()==q["feature_orbit"]
   seen[k]=(phase(b),path,q["gid"] in held,b.is_check(),isinstance(q["own_root_cp"],int) and abs(q["own_root_cp"])<=600)
  x=seen[k];ph[x[0]]+=1;s["known_path_hits"]+=x[1];s["held_gid"]+=x[2];s["in_check"]+=x[3];s["cp_pass"]+=x[4];s["strict_phase_path_gid_cp_pass"]+=x[0] in ("mid","end") and not any(x[1:4]) and x[4]
 infos.append({"file":str(p.relative_to(N)),"sha256":h,"receipt_sha256":sha(rec) if rec.exists() else None,"rows":len(rows),"phase":dict(ph),"stats":dict(s)})
allcounts=collections.Counter()
for x in seen.values():
 allcounts[x[0]]+=1;allcounts["known_path_hits"]+=x[1];allcounts["held_gid"]+=x[2];allcounts["strict_phase_path_gid_cp_pass"]+=x[0] in ("mid","end") and not any(x[1:4]) and x[4]
ledgers=sorted(pathlib.Path("blackthink-audit").rglob("games.jsonl"))+sorted(pathlib.Path("blackthink-audit").rglob("all-trajectories.jsonl"))
group=collections.Counter()
for f in set(ledgers):
 parts=f.parts
 if "handover-g3" in parts and "runs" in parts: group["prior-production-runs"]+=1
 elif any(k in parts for k in ("calibration","diagnostic","confirm","endgame","smoke","pre-switch-real","g4-mid-smoke-eval-only-20261230","g4-mid-generated-smoke-eval-only-20261230")):group["prior-test-or-smoke"]+=1
 else: group["unclassified"]+=1
wdl=N/"g4-wdl-provenance-audit-20261231.json"; wdl_sha=sha(wdl);assert wdl_sha=="80ff0f01536b4fae3eca6b131e5c7860cb790fa196640d0e5656f93836ba2146"
result=dict(status="BLOCK_NO_PROVEN_UNUSED_MID_END_SOURCE",known_union_sha=sha(U),held_gid_sha=sha(G),wdl_audit_sha=wdl_sha,pool_files=infos,pool_total_alias_rows=sum(i["rows"] for i in infos),unique_gid_prefix=len(seen),unique_gid=len(set(x[0] for x in seen)),unique_stats=dict(allcounts),full_game_ledger_file_categories=dict(group),eligible_frozen_root_count=0,limitations="Strict no prior-assigned/tested source rule precludes production/test game ledgers regardless of whether a particular board made final training; candidate prefix pools are all opening phase. Existing historical BTDs are not full histories. No full prior train orbit crossjoin performed because zero root candidates passed phase before that prerequisite. Novel own full histories and new disjoint source IDs required; do not infer unavailable unrecorded histories. All input untouched; no engine runs, no root frozen.",wall_seconds=time.monotonic()-t)
path=O/"receipt.json"
with path.open("x") as f:json.dump(result,f,indent=2,sort_keys=True)
print(json.dumps({k:v for k,v in result.items() if k!="pool_files"},indent=2));print("receipt",sha(path))
