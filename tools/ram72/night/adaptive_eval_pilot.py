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
    selected={};counts=collections.Counter();used_orbits=set();used_games=set();scanned=[]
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
                    split="tune" if stable(a.seed,"split",seed)%2==0 else "verify"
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
                    if all(counts[s,c]==a.per_class for s in ("tune","verify") for c in CLASSES):break
            if len(selected)==a.per_class*16:break
        scanned.append(loc)
        if len(selected)==a.per_class*16:break
    need={s:{c:a.per_class-counts[s,c] for c in CLASSES} for s in ("tune","verify")}
    # Fail closed on sparse classes rather than silently reshuffling definition or hand filling.
    require(len(selected)==a.per_class*16,"underfilled frozen sample, missing="+json.dumps(need))
    out=pathlib.Path(a.out);out.mkdir(exist_ok=False)
    m={"schema":"OP3700_ADAPTIVE_EVAL_V1","scope":"EVAL_ONLY; historical coverage partial; never train these starts","seed":a.seed,"per_class":a.per_class,"quality_path":str(inv),"quality_sha256":a.quality_sha,"digest_pins":[[h,str(p)] for h,p in ds],"exact_pins":[[h,str(p)] for h,p in extras],"scanned_receipts":scanned,"counts":{s:{c:counts[s,c] for c in CLASSES} for s in ("tune","verify")},"classes":CLASSES,"depths":DEPTHS,"starts":list(sorted(selected.values(),key=lambda p:stable(a.seed,p["game_id"])))}
    atomic_write(out/"manifest.json",m)
    (out/"eval-only-orbits.hex").write_text("".join(k.hex()+"\n" for k in sorted(used_orbits)))
    # Full source game IDs also quarantined against later game-level split. Frozen source
    # trajectories have shared early openings naturally; only evaluated starts claimed disjoint.
    (out/"eval-only-source-game-ids.txt").write_text("".join(str(x)+"\n" for x in sorted(used_games)))
    print(json.dumps({"sha256":sha(out/"manifest.json"),"starts":len(selected),"counts":m["counts"]},sort_keys=True))

TELE=re.compile(r"ram72 nodes (\d+) score (-?\d+) depth (\d+) completed (\S+) played (\S+) hidden (\d+)")
def query(eng,b,budget,marker):
    # game marker forces ucinewgame before each search; explicit clear required if provided.
    if "Clear Hash" in eng.options:eng.configure({"Clear Hash":None})
    t=time.monotonic();r=eng.play(b,chess.engine.Limit(nodes=budget),game=marker,info=chess.engine.INFO_ALL);dt=time.monotonic()-t
    m=TELE.fullmatch(r.info.get("string",""));require(m is not None,"missing instrumented output")
    n,cp,depth,completed,played,hidden=m.groups();n,cp,depth,hidden=int(n),int(cp),int(depth),int(hidden)
    require(hidden==768,"NNUE fallback");require(r.move is not None and r.move in b.legal_moves and played==r.move.uci(),"illegal/mismatched bestmove")
    require(0<n<=budget+max(64,budget//100),"bad actual nodes")
    return dict(budget=budget,nodes=n,cp=cp,depth=depth,aligned=completed==played,completed=completed,played=played,seconds=dt,usable=completed==played and depth>0 and abs(cp)<31999)

def search(a):
    mf=pathlib.Path(a.manifest);assert_sha(mf,a.manifest_sha);m=read_json(mf)
    require(m["schema"]=="OP3700_ADAPTIVE_EVAL_V1" and m["depths"]==list(DEPTHS),"wrong manifest")
    assert_sha(pathlib.Path(a.engine),a.engine_sha);assert_sha(pathlib.Path(a.network),a.network_sha)
    require(a.network_sha.startswith("73fa6381fed50374"),"not G3-E04")
    o=pathlib.Path(a.out);o.mkdir(exist_ok=False)
    meta=dict(scope="EVAL_ONLY",manifest_sha256=a.manifest_sha,engine_sha256=a.engine_sha,network_sha256=a.network_sha,split=a.split,depths=DEPTHS,hash_mb=64,threads=1,source_sha256=sha(__file__))
    atomic_write(o/"meta.json",meta)
    start=time.monotonic();actual=0;count=0;seen=set()
    with chess.engine.SimpleEngine.popen_uci([a.engine],timeout=30) as eng:
        require(all(k in eng.options for k in ("EvalFile","Threads","Hash")),"missing pinned UCI options")
        eng.configure({"EvalFile":a.network,"Threads":1,"Hash":64})
        for p in (v for v in m["starts"] if v["split"]==a.split):
            require(p["game_id"] not in seen,"duplicate gid");seen.add(p["game_id"])
            b=chess.Board()
            for u in p["history"]:b.push(b.parse_uci(u))
            require(b.fen(en_passant="fen")==p["fen"] and orbit(b).hex()==p["feature_orbit"],"history identity mismatch")
            # Deterministic budget order shuffled per position; fixed seed, no use of search outcomes.
            order=list(DEPTHS);random.Random(stable(m["seed"],"depth",p["game_id"])).shuffle(order)
            res={}
            for d in order:
                require(time.monotonic()-start<a.wall_limit,"wall cap reached")
                require(actual+d+max(64,d//100)<=a.node_cap,"node cap reached")
                q=query(eng,b,d,object());actual+=q["nodes"];res[str(d)]=q
            with (o/"queries.jsonl").open("a") as f:f.write(json.dumps(dict(gid=p["game_id"],split=a.split,category=p["category"],orbit=p["feature_orbit"],results=res),sort_keys=True)+"\n");f.flush()
            count+=1
    require(count==m["per_class"]*8,"incomplete split")
    atomic_write(o/"receipt.json",dict(meta,status="EVAL_ONLY_COMPLETE",count=count,actual_nodes=actual,wall_seconds=time.monotonic()-start,queries_sha256=sha(o/"queries.jsonl")))

# Frozen policy grid; do not estimate 200k labels from orientation/terminal outcomes.
# 5k input uses no unobserved higher-budget score. Each attempted lower search
# is charged. Stop at 100k maximum output; 200k reserved only as reference here;
# separate exploratory branch can enable 200k for unstable labels later.
def adaptive(r,cat,threshold,hard):
    used=0;prev=None;chosen=None
    for d in (5000,10000,20000,40000,100000):
        q=r[str(d)];used+=q["nodes"];chosen=q
        if not q["usable"]:prev=None;continue
        if d==5000:
            if cat not in hard and abs(q["cp"])<threshold:return q,used
        elif prev and prev["usable"]:
            same=q["played"]==prev["played"]
            delta=abs(q["cp"]-prev["cp"])
            if same and delta<=threshold:return q,used
        prev=q
    return chosen,used
def summaries(rows,policy):
    out=collections.defaultdict(lambda:collections.Counter())
    for z in rows:
        r=z["results"];ref=r["200000"];q,n=policy(r,z["category"])
        for cat in ("ALL",z["category"]):
            s=out[cat];s["positions"]+=1;s["nodes"]+=n
            if q["usable"] and ref["usable"]:
                s["valid"]+=1;s["abs_cp_error"]+=abs(q["cp"]-ref["cp"]);s["move_agrees"]+=q["played"]==ref["played"]
                s["sign_flip_100"]+=abs(ref["cp"])>=100 and q["cp"]*ref["cp"]<0
            else:s["invalid"]+=1
    return {k:dict(v,mean_nodes=v["nodes"]/v["positions"],coverage=v["valid"]/v["positions"],mae=(v["abs_cp_error"]/v["valid"] if v["valid"] else None),move_agreement=(v["move_agrees"]/v["valid"] if v["valid"] else None)) for k,v in out.items()}
def load_runs(path,msha,split):
    p=pathlib.Path(path);r=read_json(p/"receipt.json");require(r["status"]=="EVAL_ONLY_COMPLETE" and r["split"]==split and r["manifest_sha256"]==msha,"receipt mismatch")
    assert_sha(p/"queries.jsonl",r["queries_sha256"]);zs=[json.loads(s) for s in (p/"queries.jsonl").open()]
    require(len(zs)==r["count"] and len({z["gid"] for z in zs})==len(zs),"count/ID mismatch")
    return zs
def compare(a):
    mf=pathlib.Path(a.manifest);assert_sha(mf,a.manifest_sha);m=read_json(mf)
    tune=load_runs(a.tune,a.manifest_sha,"tune")
    verify=load_runs(a.verify,a.manifest_sha,"verify")
    require(not ({z["orbit"] for z in tune}&{z["orbit"] for z in verify}),"split overlap")
    expected={s:{(p["game_id"],p["feature_orbit"]) for p in m["starts"] if p["split"]==s} for s in ("tune","verify")}
    for label,zs in (("tune",tune),("verify",verify)):
        require({(z["gid"],z["orbit"]) for z in zs}==expected[label],"unfrozen result")
    def fixed(d):return lambda r,c:(r[str(d)],r[str(d)]["nodes"])
    hard=("pawn","rook_pawn_rook","other_rook","minor","defensive_proxy","advantage")
    scored=[]
    base=summaries(tune,fixed(20000))["ALL"]
    for threshold in (20,40,80):
        for classes in ((),hard):
            s=summaries(tune,lambda r,c:adaptive(r,c,threshold,classes))["ALL"]
            # At equal or lower actual cost only; no extra invalid labels vs fixed comparator.
            if s["mean_nodes"]<=base["mean_nodes"] and s["coverage"]>=base["coverage"] and s["mae"] is not None:
                scored.append((s["mae"],s["mean_nodes"],threshold,classes,s))
    result=dict(scope="EVAL_ONLY_DIAGNOSTIC",manifest_sha256=a.manifest_sha,reference="same G3 200k, not ground truth",tune_base=base,verify_fixed={str(d):summaries(verify,fixed(d)) for d in DEPTHS[:-1]})
    if scored:
        _,_,threshold,classes,tstats=min(scored)
        pol=lambda r,c:adaptive(r,c,threshold,classes)
        vst=summaries(verify,pol);result.update(threshold=threshold,hard_classes=classes,tune_selected=tstats,verify_adaptive=vst)
        # One game per row; paired bootstrap on the pre-frozen complete-case set.
        for name,zs in [("ALL",verify)]+[(c,[z for z in verify if z["category"]==c]) for c in CLASSES]:
            diffs=[]
            for z in zs:
                r=z["results"];q,_=pol(r,z["category"]);baseq=r["20000"];ref=r["200000"]
                if q["usable"] and baseq["usable"] and ref["usable"]:diffs.append(abs(q["cp"]-ref["cp"])-abs(baseq["cp"]-ref["cp"]))
            if diffs:
                x=np.array(diffs);rng=np.random.default_rng(stable(m["seed"],name))
                ci=np.quantile(x[rng.integers(0,len(x),(2000,len(x)))].mean(axis=1),[.025,.975])
                vst[name]["complete_case_paired_delta_mae"]={"n":len(x),"mean":float(x.mean()),"ci95":[float(v) for v in ci]}
        result["note"]="Compare actual verify costs, coverage and class error/CI; no automatic adoption. Syzygy evaluation and timed gameplay still required."
    else:result["note"]="No policy satisfied tune cost/coverage gate; fixed budgets remain control."
    atomic_write(pathlib.Path(a.out),result);print(json.dumps(result,sort_keys=True))

def main():
 p=argparse.ArgumentParser();sp=p.add_subparsers(dest="cmd",required=True)
 f=sp.add_parser("freeze")
 for k in ("root","quality","quality-sha","out"):f.add_argument("--"+k,required=True)
 f.add_argument("--digest",action="append",required=True,help="SHA256:absolute-path; op3700 historical union + UHO")
 f.add_argument("--exclude",action="append",required=True,help="SHA256:absolute-path to exact hex orbit source")
 f.add_argument("--seed",type=int,default=370020261230);f.add_argument("--per-class",type=int,choices=(16,250),default=16)
 f.set_defaults(fn=freeze)
 s=sp.add_parser("search")
 for k in ("manifest","manifest-sha","engine","engine-sha","network","network-sha","out"):s.add_argument("--"+k,required=True)
 s.add_argument("--split",choices=("tune","verify"),required=True);s.add_argument("--node-cap",type=int,required=True);s.add_argument("--wall-limit",type=float,required=True);s.set_defaults(fn=search)
 c=sp.add_parser("compare")
 for k in ("manifest","manifest-sha","tune","verify","out"):c.add_argument("--"+k,required=True)
 c.set_defaults(fn=compare)
 a=p.parse_args();a.fn(a)
if __name__=="__main__":main()
