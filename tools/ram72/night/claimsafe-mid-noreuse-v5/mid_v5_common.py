"""MID no-reuse V5 isolated scheduler, immutable query-source binding and durable IO."""
import collections,functools,hashlib,json,os,pathlib
from verify_night_selfplay import sha,require,orbit
import chess
D=pathlib.Path(__file__).resolve().parent
FIELDS=("gid","original_seed","source_budget","source_kind","source_worker_cpu","line_index","line_sha256","ledger_sha256","worker_receipt_sha256","ply","feature_orbit","root_score_budget")
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def h(x):return hashlib.sha256(canonical(x)).hexdigest()
def load(p):return json.loads(p.read_bytes())
def syncdir(p):
 fd=os.open(str(p),os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def durable(p,x,replace=False):
 b=json.dumps(x,sort_keys=True,indent=2).encode()+b'\n'
 target=p.with_name(p.name+'.pending') if replace else p
 with target.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 if replace:os.replace(target,p)
 syncdir(p.parent)
def append(f,x):f.write(canonical(x)+b'\n');f.flush();os.fsync(f.fileno())
@functools.lru_cache(maxsize=1)
def pool():
 p=pathlib.Path(os.environ["RAM72_MID_POOL_DIR"]).resolve();r=p/"receipt.json"
 require(sha(r)==os.environ["RAM72_MID_POOL_RECEIPT_SHA"],"pool receipt hash")
 x=load(r);require(x["status"]=="OWN_G3_MID_PREFIX_POOL_QUARANTINE_ONLY_NO_TRAINING" and x["source_kind"]=="OWN_G3_NEAR_BEST_PREFIX_GENERATION","wrong scope")
 require(x["pool_count"]>=1024 and x["source_gid_count"]==x["root_orbits"]==x["pool_count"],"pool cardinality")
 require(x["engine_sha"]=="2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa" and x["net_sha"]=="73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1","G3 source identity")
 q=p/"pool.jsonl";require(sha(q)==x["pool_sha"],"pool file hash")
 rows=[json.loads(l)for l in q.open()];require(len(rows)==x["pool_count"] and len({z["gid"]for z in rows})==len(rows) and len({z["feature_orbit"]for z in rows})==len(rows) and len({tuple(z["prefix"][:16])for z in rows})==len(rows),"source uniqueness")
 for z in rows:
  require(z["source_kind"]==x["source_kind"] and all(k in z for k in FIELDS) and 12<=len(z["prefix"])==z["ply"]<=20 and abs(z["own_root_cp"])<=150,"source record")
  b=chess.Board()
  for u in z["prefix"]:require(b.outcome(claim_draw=False)is None,"terminal prefix");b.push(b.parse_uci(u))
  require(b.outcome(claim_draw=False)is None and b.fen()==z["fen"] and orbit(b).hex()==z["feature_orbit"],"source legal history")
 vm=D/"variant-manifest.json";require(sha(vm)==os.environ["RAM72_MID_VARIANT_SHA"],"variant manifest hash")
 v=load(vm);require(v["status"]=="MID_V5_NOREUSE_ISOLATED" and set(v["variant_sources"])=={"mid_v5_common.py","produce_mid_v5.py","controller_mid_v5.py"},"variant inventory")
 for n,s in v["variant_sources"].items():require(sha(D/n)==s,"variant changed "+n)
 return x,rows,dict(variant="RAM72_MID_V5_NOREUSE",variant_manifest_sha=sha(vm),variant_sources=v["variant_sources"],pool_sha=x["pool_sha"],pool_receipt_sha=sha(r),known_digest_sha=x["known_digest_sha"])
def binding(known):x,_,b=pool();require(x["known_digest_sha"]==known,"stale pool gate");return b
def identity(z):return [int(z["gid"]),z["feature_orbit"]]
def selection(rows,budget,receipt):
 require(budget in(10000,20000),"budget");return sorted(range(len(rows)),key=lambda i:(h(["MID-V5-NOREUSE",receipt,budget,*identity(rows[i])]),identity(rows[i])))
def reserve(rows,used,receipt,cpus,base,seed,attempt_caps=(256,160)):
 """Contiguous reservations in remaining per-budget permutation. No cycling."""
 available={b:[i for i in selection(rows,b,receipt)if tuple(identity(rows[i]))not in used[b]]for b in (10000,20000)}
 assignments=[];caps=dict(zip((10000,20000),attempt_caps))
 require(len(cpus)<=3 and len(set(cpus))==len(cpus),"CPUs")
 # Hold lane2 for 20k; exhausted/underfilled 10k frees slots to20k.
 for lane,cpu in enumerate(cpus):
  b=10000 if lane<2 and available[10000] else 20000
  if not available[b]:continue
  ix=available[b][:caps[b]];del available[b][:len(ix)]
  assignments.append(dict(lane=lane,cpu=cpu,budget=b,game_id_base=base+lane*10000,seed_base=seed+lane*10000,sources=[dict(index=i,gid=identity(rows[i])[0],orbit=identity(rows[i])[1])for i in ix]))
 return assignments
def source(a,i,rows):
 s=a["sources"][i];require(0<=s["index"]<len(rows),"source index")
 z=rows[s["index"]];require([s["gid"],s["orbit"]]==identity(z),"source identity")
 return z
def prefix_source(z):return {k:z[k]for k in FIELDS}
def assignment_check(plan,rows):
 seen=collections.defaultdict(set);lanes=set();cpus=set();ids=set();seeds=set()
 for a in plan["assignments"]:
  lane=a["lane"];b=a["budget"];require(lane not in lanes and a["cpu"]not in cpus and b in(10000,20000),"lane/CPU/budget");lanes.add(lane);cpus.add(a["cpu"])
  require(0<len(a["sources"])<=10000,"source length")
  for i,s in enumerate(a["sources"]):
   z=source(a,i,rows);key=tuple(identity(z));gid=a["game_id_base"]+i;seed=a["seed_base"]+i
   require(key not in seen[b]and gid not in ids and seed not in seeds and 0<=gid<2**32,"duplicate/invalid reserved identity");seen[b].add(key);ids.add(gid);seeds.add(seed)
 return seen
def journals(a,starts,finish,plan_sha,rows):
 require(len(starts)==len(finish)<=len(a["sources"]),"complete START/finish cardinality")
 for i,(s,f)in enumerate(zip(starts,finish)):
  z=source(a,i,rows);expected=dict(index=i,gid=a["game_id_base"]+i,seed=a["seed_base"]+i,source=identity(z),source_index=a["sources"][i]["index"],budget=a["budget"],plan_sha=plan_sha)
  require(s==expected and all(f.get(k)==v for k,v in expected.items()),"forged/order START/finish")
  require(set(f)==set(expected)|{"nodes","reason"}and f["reason"]in("NATURAL_ELIGIBLE","HELD_AMBIGUOUS","UNRESOLVED_REJECT")and isinstance(f["nodes"],int)and f["nodes"]>=0,"finish policy")
 return {tuple(s["source"])for s in starts}
def proc_identity(pid):
 t=pathlib.Path(f"/proc/{int(pid)}/stat").read_text();f=t[t.rindex(")")+2:].split()
 require(len(f)>19 and int(t.split(" ",1)[0])==pid,"proc identity")
 return dict(pid=pid,pgid=int(f[2]),start_ticks=int(f[19]))
def spawn_inventory(plan,folder,started,ended):
 """Complete no-survivor proof only when every individual intent/spawn file binds."""
 lanes={a["lane"]for a in plan["assignments"]};ps=sha(folder/"source-plan.json")
 require(not ended["launch_failed"]and ended["all_worker_groups_empty"]and len(started["workers"])==len(ended["results"])==len(lanes),"incomplete worker inventory")
 require({x["lane"]for x in started["workers"]}=={x["lane"]for x in ended["results"]}==lanes,"worker lane coverage")
 require({p.name for p in folder.glob("spawn-intent-*.json")}=={f"spawn-intent-{i}.json"for i in lanes}and {p.name for p in folder.glob("spawn-receipt-*.json")}=={f"spawn-receipt-{i}.json"for i in lanes},"spawn intent/receipt scope")
 result={}
 for x,y in zip(started["workers"],ended["results"]):
  lane=x["lane"];ip=folder/f"spawn-intent-{lane}.json";rp=folder/f"spawn-receipt-{lane}.json";i=load(ip);r=load(rp)
  require(i==dict(lane=lane,plan_sha=ps,cmd=x["cmd"],start_new_session=True),"spawn intent")
  require(r==dict(lane=lane,plan_sha=ps,intent_sha=sha(ip),identity=x["identity"]),"spawn receipt")
  ident=r["identity"];require(set(ident)=={"pid","pgid","start_ticks"}and ident["pid"]==ident["pgid"]and ident["start_ticks"]>0,"spawn identity")
  require(x["intent_sha"]==sha(ip)and x["spawn_receipt_sha"]==sha(rp)and y["identity"]==ident and y["lane"]==lane and y["exit"]==0 and not y["group_survivors"],"worker completion identity")
  result[lane]=ident
 return result
def crash_state(marker,stage,public,worker_clean):
 if not worker_clean:return "FAILED_RAW_RETAINED_NO_RESTART"
 if marker and stage and not public:return "COMMITTED_STAGE_VERIFY_THEN_PUBLISH_ROOT_RECOVERY"
 if marker and public and not stage:return "COMMITTED_PUBLISHED_VERIFY_STATUS_ROOT_RECOVERY"
 if not marker and stage and not public:return "UNCOMMITTED_STAGE_HOLD_RESERVED_ROOT_RECOVERY"
 return "AMBIGUOUS_HOLD_ALL_NO_RESTART"
