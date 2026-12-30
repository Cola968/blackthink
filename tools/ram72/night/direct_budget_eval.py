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
    prior=pathlib.Path(a.prior_manifest);assert_sha(prior,a.prior_manifest_sha);old=read_json(prior)
    require(a.prior_manifest_sha=="89a0bd8a6ea679f44f0db9989ff4b24572655c692a4e467e65210164dc51679b","prior pilot mismatch")
    require(len(old["starts"])==256,"prior pilot count")
    prior_ids={z["game_id"] for z in old["starts"]}
    protected.update(bytes.fromhex(z["feature_orbit"]) for z in old["starts"])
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
    m={"schema":"OP3700_DIRECT_EVAL_V1","scope":"EVAL_ONLY; historical coverage partial; never train these starts","seed":a.seed,"prior_manifest_sha256":a.prior_manifest_sha,"per_class":a.per_class,"quality_path":str(inv),"quality_sha256":a.quality_sha,"digest_pins":[[h,str(p)] for h,p in ds],"exact_pins":[[h,str(p)] for h,p in extras],"scanned_receipts":scanned,"counts":{s:{c:counts[s,c] for c in CLASSES} for s in ("verify",)},"classes":CLASSES,"depths":DEPTHS,"starts":list(sorted(selected.values(),key=lambda p:stable(a.seed,p["game_id"])))}
    atomic_write(out/"manifest.json",m)
    (out/"eval-only-orbits.hex").write_text("".join(k.hex()+"\n" for k in sorted(used_orbits)))
    # Full source game IDs also quarantined against later game-level split. Frozen source
    # trajectories have shared early openings naturally; only evaluated starts claimed disjoint.
    (out/"eval-only-source-game-ids.txt").write_text("".join(str(x)+"\n" for x in sorted(selected)))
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


D=(5000,10000,20000,40000,100000)
MATE=31744
POLICY={"advantage":40000,"defensive_proxy":20000,"mid_balanced":40000,"mid_imbalanced":20000,"minor":10000,"other_rook":10000,"pawn":10000,"rook_pawn_rook":10000}
def valid(q):return q["aligned"] and q["depth"]>0
def mate(q):
 c=q["cp"];return (1 if c>0 else -1) if abs(c)>=MATE else 0
def proxy(q):
 c=q["cp"];return float(c>0) if mate(q) else 1/(1+__import__("math").exp(-c/400))
def entry(q,y):
 if not valid(y):return dict(n=q["nodes"],coverage=0,refs=0,loss=0.,mate_disagree=0,falsemate=0)
 if not valid(q):return dict(n=q["nodes"],coverage=0,refs=1,loss=1.,mate_disagree=0,falsemate=0)
 return dict(n=q["nodes"],coverage=1,refs=1,loss=abs(proxy(q)-proxy(y)),mate_disagree=int(mate(q)!=mate(y)),falsemate=int(mate(q)!=0 and mate(y)==0))
def sum_entries(x):return {k:sum(z[k] for z in x) for k in ("n","coverage","refs","loss","mate_disagree","falsemate")}
def tune(a):
 p=pathlib.Path(a.tune);receipt=p/"receipt.json";querypath=p/"queries.jsonl"
 assert_sha(receipt,"df72ad78c03257782e722adc49c9df8995b2bdd275949c82f3dca68afcb505b2")
 rec=read_json(receipt);assert_sha(querypath,"6acb8cf411a4c48a0d90e1fb3d2fefdb28837d3193c97a63608a63652427df22")
 require(rec["status"]=="EVAL_ONLY_COMPLETE" and rec["split"]=="tune" and rec["count"]==128,"not pinned tune")
 rows=[json.loads(s) for s in querypath.open()];require(len(rows)==128 and all(z["split"]=="tune" for z in rows),"tune scope")
 grid={}
 cs=sorted(CLASSES)
 for c in cs:
  zs=[z for z in rows if z["category"]==c];require(len(zs)==16,"class underfilled")
  grid[c]={d:sum_entries([entry(z["results"][str(d)],z["results"]["200000"]) for z in zs]) for d in D}
 base=sum_entries([grid[c][20000] for c in cs]);best=None
 def visit(i,mp,arr):
  nonlocal best
  if i==len(cs):
   x=sum_entries(arr)
   if x["n"]>min(base["n"],128*20000) or x["coverage"]<base["coverage"] or x["mate_disagree"]>base["mate_disagree"] or x["falsemate"]>base["falsemate"] or x["loss"]>=base["loss"]:return
   key=(x["loss"],x["n"],tuple(mp[c] for c in cs))
   if best is None or key<best[0]:best=(key,mp.copy(),x)
   return
  c=cs[i];b=grid[c][20000]
  for d in D:
   x=grid[c][d]
   if x["coverage"]<b["coverage"] or x["mate_disagree"]>b["mate_disagree"]+1 or x["loss"]>b["loss"]+0.32:continue
   mp[c]=d;visit(i+1,mp,arr+[x]);del mp[c]
 visit(0,{},[]);require(best is not None and best[1]==POLICY,"pinned policy does not reproduce")
 report={"scope":"EVAL_ONLY_TUNE_ONLY","receipt_sha256":sha(receipt),"queries_sha256":sha(querypath),"policy":best[1],"base":base,"selected":best[2],"grid":grid,"proxy":"abs(sigmoid(CP/400) difference), mate sign +/- mapped 1/0, invalid candidate penalized 1, same own 200k reference","selection":"per-class coverage >=fixed20k; class loss<=fixed+0.32; class mate disagreement<=fixed+1; aggregate actual <=20k/row, coverage no worse, losses and mate disagreements no worse; minimize sum loss then actual nodes then sorted-category budget tuple"}
 atomic_write(pathlib.Path(a.out),report);print(json.dumps(report,sort_keys=True))

def search(a):
 mf=pathlib.Path(a.manifest);assert_sha(mf,a.manifest_sha);m=read_json(mf)
 require(m["schema"]=="OP3700_DIRECT_EVAL_V1" and m["depths"]==list(DEPTHS) and m["per_class"]==16,"wrong manifest")
 pf=pathlib.Path(a.policy);assert_sha(pf,a.policy_sha);pol=read_json(pf)
 require(pol["scope"]=="EVAL_ONLY_TUNE_ONLY" and pol["policy"]==POLICY and pol["queries_sha256"]=="6acb8cf411a4c48a0d90e1fb3d2fefdb28837d3193c97a63608a63652427df22","wrong tune policy")
 require(len(m["starts"])==128 and len({p["game_id"] for p in m["starts"]})==128 and len({p["feature_orbit"] for p in m["starts"]})==128,"bad fresh sample")
 assert_sha(pathlib.Path(a.engine),a.engine_sha);assert_sha(pathlib.Path(a.network),a.network_sha)
 require(a.engine_sha=="2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa" and a.network_sha=="73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1","not pinned G3-E04")
 o=pathlib.Path(a.out);o.mkdir(exist_ok=False)
 meta=dict(scope="EVAL_ONLY",manifest_sha256=a.manifest_sha,policy_sha256=a.policy_sha,engine_sha256=a.engine_sha,network_sha256=a.network_sha,split="fresh_verify",hash_mb=64,threads=1,source_sha256=sha(__file__))
 atomic_write(o/"meta.json",meta)
 start=time.monotonic();actual=0;count=0
 with chess.engine.SimpleEngine.popen_uci([a.engine],timeout=30) as eng:
  require(all(k in eng.options for k in ("EvalFile","Threads","Hash")),"missing pinned UCI options")
  eng.configure({"EvalFile":a.network,"Threads":1,"Hash":64})
  for p in m["starts"]:
   require(p["split"]=="verify" and p["category"] in POLICY,"not fresh verification")
   b=chess.Board()
   for u in p["history"]:b.push(b.parse_uci(u))
   require(b.fen(en_passant="fen")==p["fen"] and orbit(b).hex()==p["feature_orbit"] and classify(b)==p["category"],"history identity mismatch")
   order=sorted({POLICY[p["category"]],20000,200000});random.Random(stable(m["seed"],"depth",p["game_id"])).shuffle(order)
   res={}
   for d in order:
    require(time.monotonic()-start<a.wall_limit,"wall cap reached")
    require(actual+d+max(64,d//100)<=a.node_cap,"node cap reached")
    q=query(eng,b,d,object());actual+=q["nodes"];res[str(d)]=q
   with (o/"queries.jsonl").open("a") as f:f.write(json.dumps(dict(gid=p["game_id"],split="fresh_verify",category=p["category"],orbit=p["feature_orbit"],results=res),sort_keys=True)+"\n");f.flush()
   count+=1
 require(count==128,"incomplete split")
 atomic_write(o/"receipt.json",dict(meta,status="EVAL_ONLY_COMPLETE",count=count,actual_nodes=actual,wall_seconds=time.monotonic()-start,queries_sha256=sha(o/"queries.jsonl")))

def analyze(a):
 mf=pathlib.Path(a.manifest);assert_sha(mf,a.manifest_sha);m=read_json(mf)
 p=pathlib.Path(a.run);receipt=read_json(p/"receipt.json")
 require(receipt["status"]=="EVAL_ONLY_COMPLETE" and receipt["count"]==128 and receipt["manifest_sha256"]==a.manifest_sha and receipt["policy_sha256"]==a.policy_sha,"bad completion")
 assert_sha(p/"queries.jsonl",receipt["queries_sha256"])
 rows=[json.loads(l) for l in (p/"queries.jsonl").open()];frozen={x["game_id"]:x for x in m["starts"]}
 require(len(rows)==len(frozen)==128 and len({z["gid"] for z in rows})==128,"count/duplicate")
 actual=0
 for z in rows:
  v=frozen[z["gid"]];require(z["category"]==v["category"] and z["orbit"]==v["feature_orbit"],"manifest mismatch")
  b=chess.Board()
  for u in v["history"]:b.push(b.parse_uci(u))
  require(b.fen(en_passant="fen")==v["fen"] and orbit(b).hex()==z["orbit"] and classify(b)==z["category"],"history replay mismatch")
  require(set(map(int,z["results"]))=={POLICY[z["category"]],20000,200000},"budget mismatch")
  for d,q in z["results"].items():
   require(q["budget"]==int(d) and 0<q["nodes"]<=int(d)+max(64,int(d)//100) and q["aligned"]==(q["completed"]==q["played"]) and b.parse_uci(q["played"]) in b.legal_moves,"telemetry mismatch");actual+=q["nodes"]
 require(actual==receipt["actual_nodes"],"node sum mismatch")
 report={}
 for c in ("ALL",)+CLASSES:
  zs=rows if c=="ALL" else [z for z in rows if z["category"]==c];base=[];new=[];diff=[];cpdiff=[];trans=collections.Counter()
  for z in zs:
   r=z["results"];a0,b,y=r["20000"],r[str(POLICY[z["category"]])],r["200000"]
   x0,x1=entry(a0,y),entry(b,y);base.append(x0);new.append(x1)
   if valid(y):
    diff.append(x1["loss"]-x0["loss"])
    if valid(a0) and valid(b):
     trans[(mate(a0),mate(b),mate(y))]+=1
     if mate(a0)==mate(b)==mate(y)==0:cpdiff.append(abs(b["cp"]-y["cp"])-abs(a0["cp"]-y["cp"]))
  def stats(vals):
   if not vals:return None
   x=np.array(vals);rng=np.random.default_rng(stable(m["seed"],c,len(vals)))
   q=np.quantile(x[rng.integers(0,len(x),(10000,len(x)))].mean(axis=1),[.025,.975])
   return {"n":len(x),"mean":float(x.mean()),"ci95":[float(v) for v in q]}
  report[c]={"base":sum_entries(base),"policy":sum_entries(new),"proxy_error_delta":stats(diff),"complete_case_finite_cp_delta":stats(cpdiff),"aligned_mate_transition_triples":{str(k):v for k,v in trans.items()}}
 allr=report["ALL"];bs,ps=allr["base"],allr["policy"];ci=allr["proxy_error_delta"]["ci95"]
 gates={"actual_policy_nodes_le_fixed_and_20k":ps["n"]<=min(bs["n"],128*20000),"coverage_no_worse":ps["coverage"]>=bs["coverage"],"mate_disagreement_no_worse":ps["mate_disagree"]<=bs["mate_disagree"],"falsemates_no_worse":ps["falsemate"]<=bs["falsemate"],"proxy_ci_upper_below_zero":ci[1]<0,"each_class_coverage_and_no_catastrophic_proxy_regression":all(report[c]["policy"]["coverage"]>=report[c]["base"]["coverage"] and report[c]["policy"]["loss"]<=report[c]["base"]["loss"]+.32 and report[c]["policy"]["mate_disagree"]<=report[c]["base"]["mate_disagree"]+1 for c in CLASSES)}
 result={"scope":"EVAL_ONLY_FRESH_DIAGNOSTIC","policy":POLICY,"actual_all_search_nodes":actual,"gates":gates,"status":"PASS_DIAGNOSTIC_ONLY" if all(gates.values()) else "NO_ADOPTION_DIAGNOSTIC_GATE","results":report,"limitations":"same own 200k reference not ground truth, modest n, source-game/orbit disjoint only known holdouts, no gameplay Elo evidence; no training or production adoption even if pass"}
 atomic_write(pathlib.Path(a.out),result);print(json.dumps(result,sort_keys=True))

def main():
 p=argparse.ArgumentParser();sp=p.add_subparsers(dest="cmd",required=True)
 t=sp.add_parser("tune")
 t.add_argument("--tune",required=True);t.add_argument("--out",required=True);t.set_defaults(fn=tune)
 f=sp.add_parser("freeze")
 for k in ("root","quality","quality-sha","prior-manifest","prior-manifest-sha","out"):f.add_argument("--"+k,required=True)
 f.add_argument("--digest",action="append",required=True);f.add_argument("--exclude",action="append",required=True)
 f.add_argument("--seed",type=int,default=370020261231);f.add_argument("--per-class",type=int,choices=(16,),default=16);f.set_defaults(fn=freeze)
 s=sp.add_parser("search")
 for k in ("manifest","manifest-sha","policy","policy-sha","engine","engine-sha","network","network-sha","out"):s.add_argument("--"+k,required=True)
 s.add_argument("--node-cap",type=int,required=True);s.add_argument("--wall-limit",type=float,required=True);s.set_defaults(fn=search)
 c=sp.add_parser("analyze")
 for k in ("manifest","manifest-sha","run","policy-sha","out"):c.add_argument("--"+k,required=True)
 c.set_defaults(fn=analyze)
 a=p.parse_args();a.fn(a)
if __name__=="__main__":main()
