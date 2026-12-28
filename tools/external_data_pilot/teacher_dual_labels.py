#!/usr/bin/env python3
"""Immutable dual-label quarantine plan and receipt audit. Never starts an engine."""
import argparse,collections,hashlib,json,math,pathlib,re,sqlite3,time
import chess
from pilot import canon,pack,key,position,strata,sha,SOURCE
P=pathlib.Path
MIB=1024**2
BUDGETS=(2500,5000,20000,40000,200000)
PHASES=("opening_like","mid","end")
HISTORY="fen4_plus_zero_clock_no_history"
KEY_ROLES={"own_train","own_validation","prior_test","prior_external","protected_variants"}|{f"sealed_holdout_{i:02d}" for i in range(1,9)}
def hexpin(x,n=64):return isinstance(x,str) and re.fullmatch("[0-9a-f]{"+str(n)+"}",x) is not None
def pinned(p,h,cap=64*MIB):
    p=P(p)
    if p.stat().st_size>cap or sha(p)!=h:raise ValueError("pinned digest/cap")
    return p
def read(p,h):return json.loads(pinned(p,h).read_bytes())
def check(x,source=None):
    if source and x.get("source_prefix_sha256",x.get("verified_first_million_sha256"))!=source:raise ValueError("source binding")
    b=chess.Board(x["fen4"]+" 0 1");s=strata(b);k=key(pack(b,0,0));cp=x["original_cp_white"];pr=x.get("balanced_selection",{})
    if len(x["fen4"].split())!=4 or not b.is_valid() or position(b)!=x["fen4"] or k.hex()!=x["network_key"] or x["strata"]!=s:raise ValueError("canonical identity")
    if type(cp) is not int or x["projected_cp_stm"]!=(cp if b.turn else -cp):raise ValueError("source sign")
    if not hexpin(pr.get("input_candidate_sha256")) or type(pr.get("input_candidate_row")) is not int or pr["input_candidate_row"]<=0 or type(x.get("line")) is not int or x["line"]<=0:raise ValueError("provenance")
    return b,k,s
def cluster(s):return canon([s["material"],s["pawn_structure"]])
def plan_row(x,split,idx):
    b,k,s=check(x)
    return {"id":hashlib.sha256(k+b"BT-DUAL-LABELS-V1").hexdigest(),"split":split,"balanced_row":idx,"cluster":cluster(s),"source":x,"teacher_fen":x["fen4"]+" 0 1","history":HISTORY,"teacher_budgets":list(BUDGETS)}
def prepare(a):
    t0=time.monotonic();src=pinned(a.input,a.input_sha,512*MIB);r=read(a.report,a.report_sha);out=P(a.output)
    if not 20<=a.per_split<=512 or not 1<=a.seconds<=300:raise ValueError("audit limits")
    if (r.get("schema")!="BT_EXT_BALANCED_QUARANTINE_V1" or r.get("status")!="QUARANTINE_NO_TRAINING" or r.get("source_url")!=SOURCE or r.get("output_sha256")!=a.input_sha or r.get("trainable_rows")!=0 or not hexpin(r.get("source_prefix_sha256")) or not r.get("source_version") or not 1<=r.get("selected",0)<=100000):raise ValueError("balanced receipt")
    out.mkdir(parents=True,exist_ok=False)
    db=sqlite3.connect(out/"audit-index.sqlite")
    db.execute("CREATE TABLE c(idx INTEGER PRIMARY KEY,fen TEXT UNIQUE,k BLOB UNIQUE,cluster TEXT,split TEXT,phase TEXT,priority TEXT,row TEXT)")
    n=0
    with src.open("rb") as f:
        for l in f:
            if time.monotonic()-t0>=a.seconds or len(l)>MIB or not l.endswith(b"\n"):raise ValueError("prepare cap")
            n+=1
            if n>100000:raise ValueError("row cap")
            x=json.loads(l);b,k,s=check(x,r["source_prefix_sha256"]);g=cluster(s)
            h=hashlib.sha256((a.seed+"|"+g).encode()).digest();split="calibration" if h[0]<128 else "evaluation"
            pr=hashlib.sha256(a.seed.encode()+k+b"|teacher-audit|").hexdigest()
            db.execute("INSERT INTO c VALUES(?,?,?,?,?,?,?,?)",(n,x["fen4"],k,g,split,s["phase"],pr,l.decode().rstrip("\n")))
    db.commit()
    if n!=r["selected"] or sha(src)!=a.input_sha:raise ValueError("count/digest changed")
    quota={p:a.per_split//3+int(i<a.per_split%3) for i,p in enumerate(PHASES)}
    rows=[];phase_counts=collections.defaultdict(collections.Counter)
    sql="""WITH q AS(SELECT *,ROW_NUMBER() OVER(PARTITION BY cluster ORDER BY priority,idx) rank1 FROM c WHERE split=? AND phase=?) SELECT idx,row FROM q WHERE rank1=1 ORDER BY priority,idx LIMIT ?"""
    for split in ("calibration","evaluation"):
        for p in PHASES:
            for idx,row in db.execute(sql,(split,p,quota[p])):
                rows.append(plan_row(json.loads(row),split,idx));phase_counts[split][p]+=1
    db.close()
    if set(phase_counts)!={"calibration","evaluation"}:raise ValueError("insufficient groups")
    if len({x["cluster"] for x in rows})!=len(rows):raise ValueError("cluster split collision")
    outplan={"schema":"BT_EXT_DUAL_LABEL_PLAN_V1","status":"QUARANTINE_NO_TRAINING","source_url":SOURCE,"source_version":r["source_version"],"source_prefix_sha256":r["source_prefix_sha256"],"balanced_sha256":a.input_sha,"balanced_report_sha256":a.report_sha,"seed":a.seed,"per_split_cap":a.per_split,"requested_phase_quota":quota,"actual_phase_counts":phase_counts,"budgets":list(BUDGETS),"planned_nodes":len(rows)*sum(BUDGETS),"history_limitation":HISTORY,"one_per_material_pawn_cluster":True,"history_known":False,"global_holdout_verified":False,"normalization_verified":False,"trainable_rows":0,"rows":rows}
    dest=out/"plan.json";dest.write_text(canon(outplan)+"\n")
    return {"status":outplan["status"],"plan_sha256":sha(dest),"rows":len(rows),"phase_counts":phase_counts,"planned_nodes":outplan["planned_nodes"]}
def verify_plan(path,pin):
    p=read(path,pin)
    if p.get("schema")!="BT_EXT_DUAL_LABEL_PLAN_V1" or p.get("status")!="QUARANTINE_NO_TRAINING" or p.get("budgets")!=list(BUDGETS) or p.get("history_limitation")!=HISTORY or p.get("trainable_rows")!=0 or not hexpin(p.get("source_prefix_sha256")):raise ValueError("plan receipt")
    rows=p.get("rows",[])
    if not 2<=len(rows)<=1024:raise ValueError("plan row cap")
    fens=set();keys=set();ids=set();groups=set();splitcounts=collections.Counter()
    for x in rows:
        b,k,s=check(x["source"],p["source_prefix_sha256"])
        if x!=plan_row(x["source"],x["split"],x["balanced_row"]) or x["split"] not in ("calibration","evaluation") or x["id"] in ids or k in keys or x["source"]["fen4"] in fens or x["cluster"] in groups:raise ValueError("plan canonical duplicate/split mismatch")
        ids.add(x["id"]);keys.add(k);fens.add(x["source"]["fen4"]);groups.add(x["cluster"]);splitcounts[x["split"]]+=1
    if set(splitcounts)!={"calibration","evaluation"}:raise ValueError("plan split missing")
    return p,keys
def gate(a,keys):
    snap=read(a.snapshot,a.snapshot_sha)
    if snap.get("schema")!="BT_OWN_TEACHER_SNAPSHOT_V1" or snap.get("repository")!="Cola968/blackthink" or snap.get("own_engine") is not True or not hexpin(snap.get("source_commit"),40) or not snap.get("snapshot_review_reference") or snap.get("history_limitation")!=HISTORY:raise ValueError("own snapshot gate")
    for role,cap in (("binary",256*MIB),("net",256*MIB),("build_receipt",4*MIB)):
        x=snap[role];pinned(P(a.snapshot).parent/x["path"],x["sha256"],cap)
    scope=read(a.scope,a.scope_sha)
    if (scope.get("schema")!="BT_EXTERNAL_TEACHER_SCOPE_V1" or scope.get("plan_sha256")!=a.plan_sha or scope.get("snapshot_sha256")!=a.snapshot_sha or scope.get("explicit_non_protected_calibration_and_audit_authorized") is not True or scope.get("complete_protected_key_coverage_reviewed") is not True or scope.get("global_holdout_gate_passed") is not True or scope.get("protected_variants_complete") is not True or not scope.get("independent_reviewer") or not scope.get("authorization_reference") or scope.get("training_authorized") is not False):raise ValueError("independent scope/holdout gate")
    files=scope.get("exclusions",[])
    if {x["role"] for x in files}!=KEY_ROLES or len(files)!=len(KEY_ROLES):raise ValueError("all sealed and additional protected roles required")
    total=0
    for x in files:
        p=pinned(P(a.scope).parent/x["path"],x["sha256"],512*MIB)
        if type(x.get("rows")) is not int or x["rows"]<1:raise ValueError("role rows")
        n=0
        with p.open() as f:
            for l in f:
                k=bytes.fromhex(l.strip());n+=1
                if len(k)!=25 or k[-1] not in (0,1):raise ValueError("invalid exclusion key")
                if k in keys:raise ValueError("protected overlap")
        if n!=x["rows"]:raise ValueError("exclusion count mismatch")
        total+=n
    return snap,total
def command_manifest(a):
    plan,keys=verify_plan(a.plan,a.plan_sha);snap,total=gate(a,keys)
    jobs=[{"id":r["id"],"split":r["split"],"target_nodes":b,"fresh_process_required":True,"uci":["uci","setoption name Threads value 1","setoption name Hash value 64","setoption name EvalFile value <VERIFIED_OWN_NET_PATH>","isready","ucinewgame","isready","position fen "+r["teacher_fen"],"go nodes "+str(b),"quit"],"history_limitation":HISTORY} for r in plan["rows"] for b in BUDGETS]
    # Draft only. Actual UCI must wait for bestmove before quit. No process execution.
    report={"schema":"BT_OWN_TEACHER_UCI_DRAFT_V1","status":"DRAFT_COMMANDS_NOT_EXECUTED","plan_sha256":a.plan_sha,"snapshot_sha256":a.snapshot_sha,"scope_sha256":a.scope_sha,"binary_sha256":snap["binary"]["sha256"],"net_sha256":snap["net"]["sha256"],"source_commit":snap["source_commit"],"exclusion_rows_verified":total,"planned_jobs":len(jobs),"planned_nodes":len(plan["rows"])*sum(BUDGETS),"wait_for_ready_and_bestmove":True,"training_authorized":False,"jobs":jobs}
    out=P(a.output);out.mkdir(parents=True,exist_ok=False);(out/"commands.json").write_text(canon(report)+"\n")
    return {"status":report["status"],"planned_jobs":len(jobs)}
def label_check(x,row,budget,snap,a):
    fields={"id":row["id"],"budget":budget,"actual_nodes":budget,"teacher_source_commit":snap["source_commit"],"teacher_binary_sha256":snap["binary"]["sha256"],"teacher_net_sha256":snap["net"]["sha256"],"plan_sha256":a.plan_sha,"snapshot_sha256":a.snapshot_sha,"scope_sha256":a.scope_sha,"history_limitation":HISTORY,"teacher_fen":row["teacher_fen"],"fresh_process":True,"threads":1,"hash_mib":64,"score_perspective":"stm"}
    for k,v in fields.items():
        if x.get(k)!=v or type(x[k])!=type(v):raise ValueError("teacher receipt mismatch: "+k)
    cp=x.get("score_cp_stm");white=x.get("score_cp_white");elapsed=x.get("elapsed_ns");b=chess.Board(row["teacher_fen"])
    if "mate" in x or type(cp) is not int or abs(cp)>4000 or type(white) is not int or white!=(cp if b.turn else -cp) or type(elapsed) is not int or elapsed<=0:raise ValueError("teacher sign/mate/time receipt")
    pv=x.get("pv")
    if not isinstance(pv,list) or not 1<=len(pv)<=256 or pv[0]!=x.get("bestmove"):raise ValueError("PV/bestmove mismatch")
    for u in pv:b.push(b.parse_uci(u))
def sigmoid(cp):return 1/(1+math.exp(-max(-4000,min(4000,cp))/400))
def sign(x):return (x>0)-(x<0)
def metrics(rows):
    n=len(rows)
    if not n:return {"rows":0}
    return {"rows":n,"mae_cp":sum(abs(x-y) for x,y,*_ in rows)/n,"bias_cp":sum(x-y for x,y,*_ in rows)/n,"sigmoid400_mse":sum((sigmoid(x)-sigmoid(y))**2 for x,y,*_ in rows)/n,"opposite_sign_fraction":sum(sign(x)*sign(y)<0 for x,y,*_ in rows)/n,"sign_disagreement_fraction":sum(sign(x)!=sign(y) for x,y,*_ in rows)/n,"bestmove_disagreement_fraction":sum(m!=ref for _,_,_,_,m,ref in rows)/n,"actual_nodes":sum(n for _,_,n,_,_,_ in rows),"elapsed_ns":sum(t for _,_,_,t,_,_ in rows)}
def label_import(a):
    plan,keys=verify_plan(a.plan,a.plan_sha);snap,total=gate(a,keys)
    out=P(a.output);lp=pinned(a.labels,a.labels_sha,64*MIB);indexed={x["id"]:x for x in plan["rows"]};labels={}
    for l in lp.open():
        if len(l)>MIB:raise ValueError("label line cap")
        x=json.loads(l);i=x.get("id");b=x.get("budget")
        if i not in indexed or type(b) is not int or b not in BUDGETS or (i,b) in labels:raise ValueError("unexpected/duplicate teacher receipt")
        label_check(x,indexed[i],b,snap,a);labels[i,b]=x
    if len(labels)!=len(indexed)*len(BUDGETS) or sha(lp)!=a.labels_sha:raise ValueError("teacher matrix incomplete")
    out.mkdir(parents=True,exist_ok=False)
    groups=collections.defaultdict(list);outrows=[]
    for i,r in indexed.items():
        src=r["source"];ref=labels[i,200000];b=chess.Board(r["teacher_fen"]);s=src["strata"]
        original=src["projected_cp_stm"];origpv=src["selection"].get("pv","").split();origmove=origpv[0] if origpv else None
        mat=[sum(v*w for v,w in zip(x,(1,3,3,5,9,0))) for x in s["material"]]
        cpband="0-99" if abs(original)<100 else "100-299" if abs(original)<300 else "300+"
        rp=b.parse_uci(ref["bestmove"]);tactical=bool(b.is_capture(rp) or rp.promotion or b.gives_check(rp))
        tags=[("split",r["split"]),("phase",s["phase"]),("cp_band",cpband),("material",str(abs(mat[0]-mat[1]))),("ref_tactical",str(tactical)),("compensation_proxy",str(mat[0]!=mat[1] and abs(original)<=100))]
        for name,val in tags:
            k=(r["split"],name,val)
            groups[k+("original",)].append((original,ref["score_cp_stm"],0,0,origmove,ref["bestmove"]))
            for budget in BUDGETS:
                x=labels[i,budget];groups[k+(str(budget),)].append((x["score_cp_stm"],ref["score_cp_stm"],x["actual_nodes"],x["elapsed_ns"],x["bestmove"],ref["bestmove"]))
        outrows.append({"plan_row":r,"original_cp_white":src["original_cp_white"],"original_cp_stm":original,"teacher_snapshot_sha256":a.snapshot_sha,"teacher_labels":[labels[i,b] for b in BUDGETS]})
    summary=[{"split":split,"stratum":tag,"value":val,"label":b,**metrics(rows)} for (split,tag,val,b),rows in sorted(groups.items())]
    costs=[]
    for split in ("calibration","evaluation"):
        orig=metrics(groups[split,"split",split,"original"])
        for budget in BUDGETS[:-1]:
            m=metrics(groups[split,"split",split,str(budget)])
            costs.append({"split":split,"budget":budget,"proxy_mae_reduction_vs_orig_per_million_nodes":(orig["mae_cp"]-m["mae_cp"])/(m["actual_nodes"]/1e6),"proxy_mae_reduction_vs_orig_per_second":(orig["mae_cp"]-m["mae_cp"])/(m["elapsed_ns"]/1e9)})
    (out/"dual_labels.jsonl").write_text("".join(canon(x)+"\n" for x in outrows))
    report={"schema":"BT_EXT_DUAL_LABEL_AUDIT_V1","status":"QUARANTINE_NO_TRAINING","plan_sha256":a.plan_sha,"snapshot_sha256":a.snapshot_sha,"scope_sha256":a.scope_sha,"labels_sha256":a.labels_sha,"dual_labels_sha256":sha(out/"dual_labels.jsonl"),"rows":len(indexed),"teacher_labels":len(labels),"exclusion_rows_verified":total,"metrics_vs_correlated_own_200k_proxy":summary,"cost_proxy":costs,"variant_design":{"A":"own only","B":"own+external original (scale gate required)","C":"own+external teacher labels","D":"own+external mixed labels (same identities, no double weighting); recipe preregister separately"},"history_limitation":HISTORY,"normalization_verified":False,"global_admission_verified":False,"receipt_scope":"byte-pinned reviewed assertions; not signature/identity attestation; correlated 200k proxy, CP scales not calibrated; no Elo inference","trainable_rows":0}
    (out/"report.json").write_text(canon(report)+"\n");return {"status":report["status"],"rows":report["rows"],"teacher_labels":report["teacher_labels"],"metrics":len(summary)}
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    q=sub.add_parser("prepare")
    for x in ("input","input-sha","report","report-sha","output"):q.add_argument("--"+x,required=True)
    q.add_argument("--seed",default="BT-dual-labels-20261228-v1");q.add_argument("--per-split",type=int,default=128);q.add_argument("--seconds",type=int,default=120)
    for name in ("commands","import"):
        q=sub.add_parser(name)
        for x in ("plan","plan-sha","snapshot","snapshot-sha","scope","scope-sha","output"):q.add_argument("--"+x,required=True)
        if name=="import":
            for x in ("labels","labels-sha"):q.add_argument("--"+x,required=True)
    a=p.parse_args();print(canon({"prepare":prepare,"commands":command_manifest,"import":label_import}[a.cmd](a)))
if __name__=="__main__":main()
