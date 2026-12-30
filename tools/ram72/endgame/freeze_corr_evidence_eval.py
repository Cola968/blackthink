"""OP3700 adaptive budget EVAL_ONLY pilot. No training/production output.
Dependencies python-chess, numpy, verify_night_selfplay.py, frozen G3 binary.
Freeze from *original* verified overnight BTD receipts, rebuild exact histories,
lock selected start feature-orbits against all supplied historical/diagnostic keys.
No execution implicit. Run freeze/search/analyze separately, on assigned CPU only.
"""
import argparse, collections, hashlib, json, pathlib, random, re, sqlite3, struct, time
import chess, chess.engine
import numpy as np
from verify_night_selfplay import REC, orbit, packed, phase, sha, require

DEPTHS=(5000,10000,20000,40000,100000,200000)
CLASSES=("mid_balanced","mid_imbalanced","pawn","rook_pawn_rook","other_rook","minor","advantage","defensive_proxy")
def stable(*parts):
    return int.from_bytes(hashlib.sha256("|".join(map(str,parts)).encode()).digest()[:8],"big")
def digest(k):return np.uint64(int.from_bytes(hashlib.sha256(k).digest()[:8],"little"))
def in_sorted(a,k):
    x=digest(k);i=int(np.searchsorted(a,x));return i<len(a) and a[i]==x
def material(b,c):
    return sum(len(b.pieces(t,c))*v for t,v in ((1,1),(2,3),(3,3),(4,5),(5,9)))
def classify(b):
    w,z=material(b,chess.WHITE),material(b,chess.BLACK)
    diff=(w-z)*(1 if b.turn else -1)
    if phase(b)=="mid":return "mid_balanced" if abs(diff)<3 else "mid_imbalanced"
    if phase(b)!="end":return None
    wp,bp=[len(b.pieces(1,c)) for c in (True,False)]
    wr,br=[len(b.pieces(4,c)) for c in (True,False)]
    nonpawn=sum(len(b.pieces(t,c)) for t in (2,3,4,5) for c in (True,False))
    if nonpawn==0 and wp+bp:return "pawn"
    if wr==br==1 and wp+bp==1 and nonpawn==2:return "rook_pawn_rook"
    # Priority rare practical classes over coarse material flag.
    if wr+br:return "other_rook"
    if nonpawn and not any(b.pieces(5,c) for c in (True,False)) and abs(diff)<3:return "minor"
    if diff>=3:return "advantage"
    if diff<=-3:return "defensive_proxy"
    return None

def atomic_write(p,obj): 
    with p.open("x") as f:json.dump(obj,f,sort_keys=True,indent=2);f.write("\n")
def read_json(p):return json.loads(p.read_text())
def assert_sha(p,h):require(sha(p)==h,"pin mismatch "+str(p))
def check_keyfile(f,pin,set_):
    assert_sha(f,pin)
    for ln in f.open():
        k=bytes.fromhex(ln.strip());require(len(k)==25,"invalid exact orbit")
        set_.add(k)
def pin_list(values):
    out=[]
    for v in values:
        h,n=v.split(":",1);require(re.fullmatch(r"[a-f0-9]{64}",h),"pin SHA");out.append((h,pathlib.Path(n).resolve()))
    return out

def freeze(a):
    root=pathlib.Path(a.root).resolve()
    inv=pathlib.Path(a.quality);assert_sha(inv,a.quality_sha)
    qual=read_json(inv);require(qual["total_rows"]==2744065,"wrong original inventory")
    # Required digest pins include op3700 combined historical and official candidate UHO.
    ds=pin_list(a.digest);require(len(ds)>=2,"both historical and UHO digest union required")
    arrays=[]
    for h,f in ds:
        assert_sha(f,h);require(f.stat().st_size>0 and f.stat().st_size%8==0,"invalid digest file")
        arr=np.memmap(f,dtype="<u8",mode="r");require(np.all(arr[1:]>arr[:-1]),"unsorted digests")
        arrays.append(arr)
    extras=pin_list(a.exclude);require(len(extras)>=3,"explicit original diagnostics, calibration, latest diagnostic exclusions required")
    protected=set()
    for h,f in extras:check_keyfile(f,h,protected)
    # Freeze deterministic whole-game candidates from immutable verified receipt shards.
    # Split assignment by source game hash; one position per game and orbit. Exact accepted
    # BTD row (packed feature, STM, CP, gid) required; not any candidate in raw worker logs.
    prior_specs=pin_list(a.prior_manifest);require(len(prior_specs)>=2,"both earlier adaptive pilot manifests required")
    required={"89a0bd8a6ea679f44f0db9989ff4b24572655c692a4e467e65210164dc51679b","de73bc363d8f7648fe2708ec471e281eb16889a126cc0d65815dcb3c84a97519"}
    require(required.issubset({h for h,p in prior_specs}),"missing exact old manifest pins")
    prior_ids=set()
    for h,p in prior_specs:
        assert_sha(p,h);old=read_json(p)
        for z in old["starts"]:prior_ids.add(z["game_id"]);protected.add(bytes.fromhex(z["feature_orbit"]))
    selected={};counts=collections.Counter();used_orbits=set();used_games=set(prior_ids);scanned=[]
    invrows=sorted(qual["receipts"].items(),key=lambda kv:stable(a.seed,kv[0]))
    for loc,h in invrows:
        # quality receipt inventory is the authority for original wave boundaries.
        rpt=(root/loc).resolve();require(rpt.is_relative_to(root),"receipt path escape");assert_sha(rpt,h)
        rec=read_json(rpt);require(rec["status"]=="VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY","not verified")
        parent=rpt.parent;accepted=collections.defaultdict(dict)
        for nm,meta in rec["files"].items():
            f=parent/nm;assert_sha(f,meta["sha256"]);require(f.stat().st_size==meta["rows"]*REC.size,"bad BTD size")
            for row in REC.iter_unpack(f.read_bytes()):
                occ,piece,cp,wdl,stm,gid=row;k=struct.pack("<Q16sB",occ,piece,stm)
                require(k not in accepted[gid],"duplicate BTD key within game")
                accepted[gid][k]=(cp,nm)
        if parent.name=="scout-verified":
            # Use explicit wave receipts (all wave workers paths stable). Scout is excluded
            # from sampling because its sibling directory provenance differs.
            continue
        lane=parent.parent
        for worker in rec["workers"]:
            path=lane/worker["path"];rpath=path/"receipt.json";assert_sha(rpath,worker["receipt_sha256"])
            wr=read_json(rpath);gpath=path/"games.jsonl";assert_sha(gpath,wr["ledger_sha256"])
            with gpath.open() as f:
                for ln in f:
                    g=json.loads(ln);gid=g["game_id"];seed=g["seed"]
                    if gid not in accepted or gid in used_games:continue
                    split="verify"
                    b=chess.Board();hist=list(g["prefix"])
                    for m in hist:b.push(b.parse_uci(m))
                    cands=[]
                    for ply,m in enumerate(g["search"]):
                        key=packed(b);hit=accepted[gid].get(key)
                        if hit is not None and m["sel"] is True and hit[0]==m["cp"]:
                            c=classify(b);o=orbit(b)
                            if c and counts[split,c]<a.per_class and o not in used_orbits and o not in protected and not any(in_sorted(d,o) for d in arrays):
                                cands.append((stable(a.seed,gid,ply),dict(scope="EVAL_ONLY",split=split,category=c,game_id=gid,game_seed=seed,source_budget=g["budget"],source_receipt=loc,source_receipt_sha256=h,worker_receipt_sha256=worker["receipt_sha256"],source_btd=hit[1],source_search_ply=ply,history=hist.copy(),fen=b.fen(en_passant="fen"),feature_orbit=o.hex())))
                        mv=b.parse_uci(m["uci"]);b.push(mv);hist.append(m["uci"])
                    require(b.outcome(claim_draw=False) is not None and b.outcome(claim_draw=False).result()==g["result"],"full history result mismatch")
                    if cands:
                        _,p=min(cands,key=lambda x:x[0]);selected[gid]=p;counts[split,p["category"]]+=1
                        used_games.add(gid);used_orbits.add(bytes.fromhex(p["feature_orbit"]))
                    if all(counts[s,c]==a.per_class for s in ("verify",) for c in CLASSES):break
            if len(selected)==a.per_class*8:break
        scanned.append(loc)
        if len(selected)==a.per_class*8:break
    need={s:{c:a.per_class-counts[s,c] for c in CLASSES} for s in ("verify",)}
    # Fail closed on sparse classes rather than silently reshuffling definition or hand filling.
    require(len(selected)==a.per_class*8,"underfilled frozen sample, missing="+json.dumps(need))
    out=pathlib.Path(a.out);out.mkdir(exist_ok=False)
    m={"schema":"OP3700_CORR_EVAL_V1","scope":"EVAL_ONLY; historical coverage partial; never train these starts","seed":a.seed,"prior_manifest_pins":[[h,str(p)] for h,p in prior_specs],"per_class":a.per_class,"quality_path":str(inv),"quality_sha256":a.quality_sha,"digest_pins":[[h,str(p)] for h,p in ds],"exact_pins":[[h,str(p)] for h,p in extras],"scanned_receipts":scanned,"counts":{s:{c:counts[s,c] for c in CLASSES} for s in ("verify",)},"classes":CLASSES,"depths":DEPTHS,"starts":list(sorted(selected.values(),key=lambda p:stable(a.seed,p["game_id"])))}
    atomic_write(out/"manifest.json",m)
    (out/"eval-only-orbits.hex").write_text("".join(k.hex()+"\n" for k in sorted(used_orbits)))
    # Full source game IDs also quarantined against later game-level split. Frozen source
    # trajectories have shared early openings naturally; only evaluated starts claimed disjoint.
    (out/"eval-only-source-game-ids.txt").write_text("".join(str(x)+"\n" for x in sorted(selected)))
    print(json.dumps({"sha256":sha(out/"manifest.json"),"starts":len(selected),"counts":m["counts"]},sort_keys=True))


def main():
 p=argparse.ArgumentParser()
 for k in ("root","quality","quality-sha","out"):p.add_argument("--"+k,required=True)
 p.add_argument("--prior-manifest",action="append",required=True)
 p.add_argument("--digest",action="append",required=True)
 p.add_argument("--exclude",action="append",required=True)
 p.add_argument("--seed",type=int,default=370020261232);p.add_argument("--per-class",type=int,choices=(16,),default=16)
 a=p.parse_args();freeze(a)
if __name__=="__main__":main()
