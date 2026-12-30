"""Own G3 generated source prefix binding; immutable quarantine-only, no search/labels."""
import functools,hashlib,json,os,pathlib
from verify_night_selfplay import sha,require,orbit
import chess
D=pathlib.Path(__file__).resolve().parent
FIELDS=("gid","original_seed","source_budget","source_kind","source_worker_cpu","line_index","line_sha256","ledger_sha256","worker_receipt_sha256","ply","feature_orbit","root_score_budget")
@functools.lru_cache(maxsize=1)
def _load():
 p=pathlib.Path(os.environ["RAM72_MID_POOL_DIR"]).resolve();r=p/"receipt.json"
 require(sha(r)==os.environ["RAM72_MID_POOL_RECEIPT_SHA"],"pool receipt hash")
 x=json.loads(r.read_text())
 require(x["status"]=="OWN_G3_MID_PREFIX_POOL_QUARANTINE_ONLY_NO_TRAINING" and x["source_kind"]=="OWN_G3_NEAR_BEST_PREFIX_GENERATION","wrong scope or underfilled generated pool")
 require(x["pool_count"]>=1024 and x["source_gid_count"]==x["root_orbits"]==x["pool_count"],"pool cardinality")
 require(x["engine_sha"]=="2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa" and x["net_sha"]=="73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1","G3 source identity")
 data=p/"pool.jsonl";require(sha(data)==x["pool_sha"],"pool file hash")
 rows=[json.loads(l)for l in data.open()]
 require(len(rows)==x["pool_count"] and len({z["gid"]for z in rows})==len(rows) and len({z["feature_orbit"]for z in rows})==len(rows),"pool cardinality")
 for z in rows:
  require(z["source_kind"]==x["source_kind"] and all(k in z for k in FIELDS) and 12<=len(z["prefix"])==z["ply"]<=20 and abs(z["own_root_cp"])<=150,"source record")
  b=chess.Board()
  for u in z["prefix"]:require(b.outcome(claim_draw=False)is None,"terminal prefix");b.push(b.parse_uci(u))
  require(b.fen()==z["fen"] and orbit(b).hex()==z["feature_orbit"],"source legal history")
 vm=D/"variant-manifest.json";require(sha(vm)==os.environ["RAM72_MID_VARIANT_SHA"],"variant manifest hash")
 vmj=json.loads(vm.read_text());require(vmj["status"]=="MID_V1_SOURCE_ONLY_ISOLATED","variant scope")
 for n,h in vmj["variant_sources"].items():require(sha(D/n)==h,"variant source changed "+n)
 return x,rows,dict(variant="RAM72_MID_V1",variant_manifest_sha=sha(vm),variant_sources=vmj["variant_sources"],pool_sha=x["pool_sha"],pool_receipt_sha=sha(r),known_digest_sha=x["known_digest_sha"])
def binding(known_digest_sha):
 x,_,b=_load();require(x["known_digest_sha"]==known_digest_sha,"pool stale vs current protection gate");return b
def selected(seed):
 _,rows,_=_load();i=int.from_bytes(hashlib.sha256(("G4-MID-OWN-G3:"+str(seed)).encode()).digest()[:8],"big")%len(rows);return rows[i]
def prefix_moves(seed):return list(selected(seed)["prefix"])
def prefix_source(seed):
 r=selected(seed);return {k:r[k]for k in FIELDS}

