"""Create isolated source-only three-worker variant from exact original V2 source.
No production, engine query, or mutation of original generator.
"""
import argparse,hashlib,json,pathlib
PINS={"controller_v2.py":"2f4a21dd18a729db8c9f41f45a687f261c557ef68c8be01f4637b0ee23d71ec5","produce_v2.py":"9e7bafa6a74dd1275b69cd0659d7ea0ccb8b3c542179ca2ac661a850cdbc81b4"}
PREFIX="\"\"\"Immutable own opening pool selection; no search, no new label method.\"\"\"\nimport functools,hashlib,json,os,pathlib\nfrom verify_night_selfplay import sha,require\nD=pathlib.Path(__file__).resolve().parent\n@functools.lru_cache(maxsize=1)\ndef _load():\n p=pathlib.Path(os.environ[\"RAM72_MID_POOL_DIR\"]).resolve();r=p/\"receipt.json\";require(sha(r)==os.environ[\"RAM72_MID_POOL_RECEIPT_SHA\"],\"pool receipt hash\")\n x=json.loads(r.read_text());require(x[\"status\"]==\"OWN_G3_MID_PREFIX_POOL_QUARANTINE_ONLY_NO_TRAINING\",\"wrong pool scope\")\n data=p/\"pool.jsonl\";require(sha(data)==x[\"pool_sha\"],\"pool file hash\")\n rows=[json.loads(l)for l in data.open()];require(len(rows)==x[\"pool_count\"]>=1024 and len({z[\"gid\"]for z in rows})==len(rows),\"pool cardinality\")\n require(all(12<=len(z[\"prefix\"])<=20 and len(z[\"prefix\"])==z[\"ply\"] for z in rows),\"pool prefix size\")\n vm=D/\"variant-manifest.json\";require(sha(vm)==os.environ[\"RAM72_MID_VARIANT_SHA\"],\"variant manifest hash\")\n vmj=json.loads(vm.read_text());require(vmj[\"status\"]==\"MID_V1_SOURCE_ONLY_ISOLATED\",\"variant scope\")\n for n,h in vmj[\"variant_sources\"].items():require(sha(D/n)==h,\"variant source changed \"+n)\n return x,rows,dict(variant=\"RAM72_MID_V1\",variant_manifest_sha=sha(vm),variant_sources=vmj[\"variant_sources\"],pool_sha=x[\"pool_sha\"],pool_receipt_sha=sha(r),known_digest_sha=x[\"known_digest_sha\"])\ndef binding(known_digest_sha):\n x,_,b=_load();require(x[\"known_digest_sha\"]==known_digest_sha,\"pool stale vs current protection gate\");return b\ndef selected(seed):\n _,rows,_=_load();i=int.from_bytes(hashlib.sha256((\"G4-MID-V1:\"+str(seed)).encode()).digest()[:8],\"big\")%len(rows);return rows[i]\ndef prefix_moves(seed):return list(selected(seed)[\"prefix\"])\ndef prefix_source(seed):\n r=selected(seed);return {k:r[k]for k in (\"gid\",\"original_seed\",\"source_budget\",\"wave\",\"worker\",\"line_index\",\"line_sha256\",\"ledger_sha256\",\"worker_receipt_sha256\",\"ply\",\"feature_orbit\")}\n"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(s,a,b,n=1):
 assert s.count(a)==n,(a,s.count(a));return s.replace(a,b)
def create(source,out):
 assert not out.exists();out.mkdir(parents=True)
 for f,h in PINS.items():assert sha(source/f)==h
 worker=(source/"produce_v2.py").read_text()
 worker=replace(worker,"from produce_night_selfplay import prefix_moves","from mid_prefix import prefix_moves,prefix_source,binding")
 worker=replace(worker,'cfg,checked=gate_load(a.gate,a.gate_sha256,a.scope)','cfg,checked=gate_load(a.gate,a.gate_sha256,a.scope);mid_binding=binding(cfg["known_all_digests"]["sha256"])')
 worker=replace(worker,'if g:\n    logs.write','if g:\n    g["prefix_source"]=prefix_source(seed)\n    logs.write')
 worker=replace(worker,'receipt=dict(schema="RAM72_CLAIMSAFE_WORKER_V2",','receipt=dict(mid_binding=mid_binding,schema="RAM72_CLAIMSAFE_WORKER_V2",')
 controller=(source/"controller_v2.py").read_text()
 controller=replace(controller,"from produce_night_selfplay import prefix_moves,digest_hit","from produce_night_selfplay import digest_hit\nfrom mid_prefix import prefix_moves,prefix_source,binding")
 controller=replace(controller,'b=r["budget"];require(b in (10000,20000),"bad budget")','require(r["mid_binding"]==binding(cfg["known_all_digests"]["sha256"]),"mid binding mismatch")\n     b=r["budget"];require(b in (10000,20000),"bad budget")')
 controller=replace(controller,"sha(D/'produce_v2.py')","sha(D/'produce_mid.py')")
 controller=replace(controller,'v=verify(g,scope=scope)','require(g["prefix_source"]==prefix_source(g["seed"]) and 12<=len(g["prefix"])<=20,"mid prefix provenance")\n      v=verify(g,scope=scope)')
 controller=replace(controller,'board.push_uci(u)\n       if scope=="EVAL_ONLY":evalkeys.add(orbit(board))','board.push_uci(u)\n       if board.ply()>=12:require(not digest_hit(board,digest),"protected mid prefix root/path")\n       if scope=="EVAL_ONLY":evalkeys.add(orbit(board))')
 controller=replace(controller,'receipt=dict(schema="RAM72_CLAIMSAFE_VERIFIED_V2",','receipt=dict(mid_binding=binding(cfg["known_all_digests"]["sha256"]),schema="RAM72_CLAIMSAFE_VERIFIED_V2",')
 controller=replace(controller,'choices=(4,6,8),default=6','choices=(3,),default=3')
 controller=replace(controller,'cfg,checked=gate_load(gate,a.gate_sha256,"QUARANTINE_ONLY");stop=','cfg,checked=gate_load(gate,a.gate_sha256,"QUARANTINE_ONLY");binding(cfg["known_all_digests"]["sha256"]);stop=')
 controller=replace(controller,'require(len(cpus)>n,"reserve audit CPU")','require(tuple(cpus)==(0,1,6,8) and n==3,"exact M10/M20 affinity; reserve CPU8 verifier")')
 controller=replace(controller,'b=10000 if i<n//2 else 20000','b=10000 if i<2 else 20000')
 controller=replace(controller,'str(D/"produce_v2.py")','str(D/"produce_mid.py")')
 # Same existing state schema and namespace; only add explicit variant metadata.
 controller=replace(controller,'controller="CLAIMSAFE_V2",gate_sha256=a.gate_sha256','controller="CLAIMSAFE_V2",variant="RAM72_MID_V1",gate_sha256=a.gate_sha256',3)
 for name,text in (("mid_prefix.py",PREFIX),("produce_mid.py",worker),("controller_mid.py",controller)):
  compile(text,name,"exec");(out/name).write_text(text)
 manifest=dict(status="MID_V1_SOURCE_ONLY_ISOLATED",original_sources=PINS,variant_sources={n:sha(out/n)for n in ("mid_prefix.py","produce_mid.py","controller_mid.py")},notes="Same original gate/claim core/verify_claimsafe/run_trajectory/game_rows/label admission; additional exact own prefix binding and 3-worker allocation only. Future audit must use mid_prefix seed mapping, not old random prefix_moves.")
 (out/"variant-manifest.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")
 print(json.dumps(dict(manifest_sha=sha(out/"variant-manifest.json"),**manifest),sort_keys=True))
def main():
 p=argparse.ArgumentParser();p.add_argument("--source",required=True,type=pathlib.Path);p.add_argument("--out",required=True,type=pathlib.Path);a=p.parse_args();create(a.source.resolve(),a.out.resolve())
if __name__=="__main__":main()
