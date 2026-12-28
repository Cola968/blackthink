#!/usr/bin/env python3
"""Deterministic phase/STM-balanced *quarantine* sample; no data admission or training."""
import argparse, collections, contextlib, hashlib, json, pathlib, sqlite3, time
import chess
from pilot import canon, pack, key, position, strata, sha, SOURCE
from scale import strat_add, band, MIB
P=pathlib.Path
PHASES=("opening_like","mid","end")
WEIGHTS=(8,7,5)
MIXES={"40,35,25":WEIGHTS,"15,60,25":(3,12,5)}
def quota_plan(counts,cap,weights=WEIGHTS):
    # The maximum exact phase mix uses complete blocks of twenty positions.
    k=min(cap//20,*[sum(counts.get((p,c),0) for c in ("white","black"))//w for p,w in zip(PHASES,weights)])
    phase={p:k*w for p,w in zip(PHASES,weights)}
    # Feasible limits for black STM for each phase; then equal overall STM
    # whenever feasible, with minimal imbalance within phases.
    lo={p:max(0,phase[p]-counts.get((p,"white"),0)) for p in PHASES}
    hi={p:min(phase[p],counts.get((p,"black"),0)) for p in PHASES}
    target=max(sum(lo.values()),min(k*10,sum(hi.values())))
    blacks={p:max(lo[p],min(phase[p]//2,hi[p])) for p in PHASES}
    while sum(blacks.values())!=target:
        grow=sum(blacks.values())<target
        possible=[p for p in PHASES if (blacks[p]<hi[p] if grow else blacks[p]>lo[p])]
        if not possible:raise AssertionError("infeasible")
        # Prefer smallest additional imbalance in this phase; fixed tie order.
        step=1 if grow else -1
        p=min(possible,key=lambda p:(abs(2*(blacks[p]+step)-phase[p])-abs(2*blacks[p]-phase[p]),PHASES.index(p)))
        blacks[p]+=step
    return {"total":20*k,"phase":phase,"stm":{"black":target,"white":20*k-target},"stratum":{p:{"white":phase[p]-blacks[p],"black":blacks[p]} for p in PHASES}}
def compensation(s,cp):
    # This is material imbalance near a numerically equal eval, not evidence
    # of positional compensation. No engine score calibration is claimed.
    w=(1,3,3,5,9,0)
    vals=[sum(x*y for x,y in zip(c,w)) for c in s["material"]]
    return int(vals[0]!=vals[1] and abs(cp)<=100),vals[0]-vals[1]
def run(a):
    t0=time.monotonic();src=P(a.input);rp=P(a.report);out=P(a.output)
    mix=getattr(a,"mix","40,35,25")
    if mix not in MIXES:raise ValueError("unsupported explicit mix")
    weights=MIXES[mix]
    if not 20<=a.cap<=100000 or not 1<=a.seconds<=600:raise ValueError("pilot output/time limits")
    if src.stat().st_size>1024*MIB or rp.stat().st_size>16*MIB:raise ValueError("input byte caps")
    if sha(src)!=a.input_sha or sha(rp)!=a.report_sha:raise ValueError("input/report digest mismatch")
    r=json.loads(rp.read_text())
    if (r.get("schema")!="BT_EXT_SCALE_PREFIX_V1" or r.get("status")!="QUARANTINE_NO_TRAINING" or r.get("source_url")!=SOURCE or r.get("candidate_sha256")!=a.input_sha or r.get("trainable_rows")!=0 or not r.get("source_version") or not r.get("source_prefix_sha256") or not r.get("source_locator")):
        raise ValueError("invalid upstream quarantine receipt")
    if not a.synthetic_test and (r.get("raw_complete_rows") not in (100000,1000000) or r.get("target_reached") is not True or r.get("stop")!="row_cap"):raise ValueError("upstream stage incomplete")
    if type(r.get("candidate_rows")) is not int or not 1<=r["candidate_rows"]<=1000000:raise ValueError("upstream candidate count")
    # Optional second source must bind the identical raw source and immutable base report.
    # This proves receipt/identity linkage only, never actual global holdout coverage.
    rec_args=[getattr(a,k,None) for k in ("recovery","recovery_sha","recovery_report","recovery_report_sha")]
    if any(rec_args) and not all(rec_args):raise ValueError("all four recovery arguments required")
    sources=[{"file":src,"sha":a.input_sha,"report":rp,"report_sha":a.report_sha,"rows":r["candidate_rows"],"kind_counts":{"conservative":r["candidate_rows"]}}]
    if all(rec_args):
        rf,rh,rr,rrh=rec_args;rf=P(rf);rr=P(rr)
        if rf.stat().st_size>1024*MIB or rr.stat().st_size>16*MIB:raise ValueError("recovery byte caps")
        if sha(rf)!=rh or sha(rr)!=rrh:raise ValueError("recovery digest mismatch")
        rm=json.loads(rr.read_text())
        if (rm.get("schema")!="BT_EXT_RECOVERY_V1" or rm.get("status")!="QUARANTINE_NO_TRAINING" or rm.get("source_url")!=SOURCE or rm.get("source_prefix_sha256")!=r["source_prefix_sha256"] or rm.get("source_version")!=r["source_version"] or rm.get("base_candidate_sha256")!=a.input_sha or rm.get("base_report_sha256")!=a.report_sha or rm.get("candidate_sha256")!=rh or rm.get("stage_complete") is not True or rm.get("raw_rows")!=r["raw_complete_rows"] or rm.get("trainable_rows")!=0):
            raise ValueError("recovery receipt base/source mismatch or incomplete stage")
        kc=rm.get("candidate_rows_by_kind")
        if (not isinstance(kc,dict) or not set(kc)<={"deep_without_comparable_second","stable_score_different_quiet_moves"} or any(type(v) is not int or v<0 for v in kc.values())):raise ValueError("recovery count schema")
        if sum(kc.values())+r["candidate_rows"]>1000000:raise ValueError("combined candidate cap")
        sources.append({"file":rf,"sha":rh,"report":rr,"report_sha":rrh,"rows":sum(kc.values()),"kind_counts":kc})
    # Third input is a verified continuation of the same official snapshot.
    premium_args=[getattr(a,k,None) for k in ("premium_stream","premium_report","premium_report_sha")]
    if any(premium_args) and not all(premium_args):raise ValueError("all three premium arguments required")
    pm=None
    if all(premium_args):
        if len(sources)!=2:raise ValueError("premium requires pinned base and recovery")
        pf,pr,prh=premium_args;pf=P(pf);pr=P(pr)
        if pf.stat().st_size>512*MIB or pr.stat().st_size>16*MIB:raise ValueError("premium byte caps")
        if (pr.parent/"failure.json").exists() or sha(pr)!=prh:raise ValueError("premium failure or receipt digest")
        pm=json.loads(pr.read_text())
        st=pm.get("state",{});g=pm.get("prior_gate",{});http=pm.get("http",{})
        etag="6b0fc34a-54046f32a"
        first=r["raw_complete_rows"]
        if not a.synthetic_test and first!=1000000:raise ValueError("premium requires verified first million")
        if (pm.get("schema")!="BT_EXT_PREMIUM_STREAM_V1" or pm.get("status")!="QUARANTINE_NO_TRAINING" or pm.get("source_url")!=SOURCE or pm.get("source_license")!="CC0-1.0" or pm.get("source_version")!=r["source_version"] or pm.get("trainable_rows")!=0 or pm.get("normalization_verified") is not False or pm.get("global_holdout_verified") is not False or st.get("prefix_verified") is not True or st.get("prefix_sha256_observed")!=r["source_prefix_sha256"] or str(http.get("etag","")).strip('"')!=etag):
            raise ValueError("premium snapshot/receipt identity")
        if (g.get("base_report_sha256")!=a.report_sha or g.get("base_candidate_sha256")!=a.input_sha or g.get("base_rows")!=r["candidate_rows"] or g.get("recovery_included") is not True or g.get("recovery_report_sha256")!=sources[1]["report_sha"] or g.get("recovery_candidate_sha256")!=sources[1]["sha"] or g.get("recovery_rows")!=sources[1]["rows"]):raise ValueError("premium prior receipt mismatch")
        if type(st.get("rows")) is not int or not first<=st["rows"]<=5000000 or st.get("stop") not in ("target_reached","row_cap","time_cap","decoded_cap","candidate_cap","stream_end") or pm.get("target_reached") is not (st["stop"]=="target_reached"):raise ValueError("premium incomplete/error state")
        nc=pm.get("new_candidates");pc=st.get("accepted_phase")
        if (type(nc) is not int or not 0<=nc<=min(100000,st["rows"]-first) or not isinstance(pc,dict) or not set(pc)<={"mid","end"} or any(type(v) is not int or v<0 for v in pc.values()) or sum(pc.values())!=nc):raise ValueError("premium count schema")
        if not isinstance(st.get("reject"),dict) or any(type(v) is not int or v<0 for v in st["reject"].values()) or sum(st["reject"].values())+nc!=st["rows"]-first:raise ValueError("premium continuation accounting")
        ph=pm.get("candidate_sha256")
        if not ph or sha(pf)!=ph:raise ValueError("premium candidate digest")
        if nc+sum(e["rows"] for e in sources)>1000000:raise ValueError("combined candidate cap")
        sources.append({"file":pf,"sha":ph,"report":pr,"report_sha":prh,"rows":nc,"kind_counts":{"conservative_continuation":nc},"prefix_rows":first,"max_raw_line":st["rows"],"etag":etag,"expected_phase":pc})
    if out.exists():raise ValueError("refuse overwrite")
    out.mkdir(parents=True)
    db=sqlite3.connect(out/"index.sqlite")
    db.execute("""CREATE TABLE rows(
      seq INTEGER PRIMARY KEY, source_file INTEGER NOT NULL, source_row INTEGER NOT NULL, source_kind TEXT NOT NULL, raw_line INTEGER NOT NULL UNIQUE,
      off INTEGER NOT NULL, length INTEGER NOT NULL,
      fen TEXT NOT NULL UNIQUE, k BLOB NOT NULL UNIQUE, phase TEXT NOT NULL, stm TEXT NOT NULL,
      cpband TEXT NOT NULL, comp INTEGER NOT NULL, pawn TEXT NOT NULL, material TEXT NOT NULL,
      cluster TEXT NOT NULL, depth INTEGER NOT NULL, knodes INTEGER NOT NULL, tie TEXT NOT NULL)""")
    db.execute("CREATE INDEX pick_stratum ON rows(phase,stm)")
    counts=collections.Counter();before=collections.defaultdict(collections.Counter);after=collections.defaultdict(collections.Counter)
    input_comp=collections.Counter();output_comp=collections.Counter();n=0
    input_kind=collections.Counter();output_kind=collections.Counter();input_kind_strata=collections.defaultdict(lambda:collections.defaultdict(collections.Counter));output_kind_strata=collections.defaultdict(lambda:collections.defaultdict(collections.Counter))
    selected=collections.Counter();selected_positions=set();selected_pawns=set();selected_material=set();selected_clusters=set()
    try:
        for source_idx,entry in enumerate(sources):
          local_row=0;local_kind=collections.Counter();local_phase=collections.Counter()
          with entry["file"].open("rb") as f:
            while True:
                off=f.tell();l=f.readline(MIB+1)
                if not l:break
                if len(l)>MIB or not l.endswith(b"\n"):raise ValueError("oversized or partial candidate row")
                if time.monotonic()-t0>=a.seconds:raise ValueError("index time cap")
                n+=1;local_row+=1
                if n>1000000:raise ValueError("candidate row cap")
                x=json.loads(l)
                if source_idx==2:
                    if x.get("verified_first_million_sha256")!=r["source_prefix_sha256"] or x.get("source_snapshot_etag")!=entry["etag"] or x.get("selection_kind")!="conservative_continuation":raise ValueError("premium row snapshot/kind mismatch")
                    kind="conservative_continuation";lower=entry["prefix_rows"]+1;upper=entry["max_raw_line"]
                else:
                    if x["source_prefix_sha256"]!=r["source_prefix_sha256"]:raise ValueError("source mismatch")
                    kind="conservative" if source_idx==0 else x.get("recovery_kind")
                    lower=1;upper=r["raw_complete_rows"]
                if kind not in entry["kind_counts"] or (source_idx==0 and "recovery_kind" in x):raise ValueError("source kind mismatch")
                local_kind[kind]+=1
                if type(x["line"]) is not int or not lower<=x["line"]<=upper:raise ValueError("source row coordinate")
                b=chess.Board(x["fen4"]+" 0 1")
                s=strata(b);fen=position(b);k=key(pack(b,0,0));stm="white" if b.turn else "black"
                if not b.is_valid() or len(x["fen4"].split())!=4 or fen!=x["fen4"] or k.hex()!=x["network_key"] or s!=x["strata"]:raise ValueError("canonical mismatch")
                cp=x["original_cp_white"];m=x["selection"]
                if type(cp) is not int or x["projected_cp_stm"]!=(cp if b.turn else -cp) or type(m["depth"]) is not int or type(m["knodes"]) is not int:raise ValueError("label metadata mismatch")
                comp,imbalance=compensation(s,cp);pawn=canon(s["pawn_structure"]);mat=canon(s["material"]);cluster=canon([s["material"],s["pawn_structure"]])
                tie=hashlib.sha256(k+b"balanced-quarantine-v1").hexdigest()
                cpband=band(abs(cp),(50,100,200,400,600))
                try:
                    db.execute("INSERT INTO rows VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(n,source_idx,local_row,kind,x["line"],off,len(l),fen,k,s["phase"],stm,cpband,comp,pawn,mat,cluster,m["depth"],m["knodes"],tie))
                except sqlite3.IntegrityError as e:
                    raise ValueError("duplicate exact FEN4, network key, or source row across inputs") from e
                counts[(s["phase"],stm)]+=1;local_phase[s["phase"]]+=1;strat_add(before,b,cp,m,s);input_comp[str(comp)]+=1
                input_kind[kind]+=1;strat_add(input_kind_strata[kind],b,cp,m,s)
                if n%10000==0:db.commit()
          if local_row!=entry["rows"] or dict(local_kind)!={k:v for k,v in entry["kind_counts"].items() if v}:raise ValueError("candidate count/kind mismatch")
          if sha(entry["file"])!=entry["sha"]:raise ValueError("input changed during indexing")
          if source_idx==1 and pm:
            prior_count=dict((p,sum(counts[(p,c)] for c in ("white","black"))) for p in PHASES if sum(counts[(p,c)] for c in ("white","black")))
            if prior_count!=pm.get("prior_phase"):raise ValueError("premium prior phase mismatch")
          if source_idx==2:
            if dict(local_phase)!=entry["expected_phase"]:raise ValueError("premium candidate phase mismatch")
            combined_count=dict((p,sum(counts[(p,c)] for c in ("white","black"))) for p in PHASES if sum(counts[(p,c)] for c in ("white","black")))
            if combined_count!=pm.get("combined_phase"):raise ValueError("premium combined phase mismatch")
        db.commit()
        if n!=sum(e["rows"] for e in sources):raise ValueError("combined candidate count mismatch")
        plan=quota_plan(counts,a.cap,weights)
        before_distinct={name:db.execute(f"SELECT count(DISTINCT {name}) FROM rows").fetchone()[0] for name in ("pawn","material","cluster")}
        # Deterministic round robin across cp/comp bins. Inside any bin,
        # first visit distinct pawn+material clusters, preferring deeper
        # and more expensive searches before choosing second cluster member.
        sql="""WITH cr AS(
            SELECT *,ROW_NUMBER() OVER(PARTITION BY cpband,comp,cluster ORDER BY depth DESC,knodes DESC,tie,seq) AS c_rank
            FROM rows WHERE phase=? AND stm=?),
          sr AS(
            SELECT *,ROW_NUMBER() OVER(PARTITION BY cpband,comp ORDER BY c_rank,depth DESC,knodes DESC,tie,seq) AS s_rank FROM cr)
          SELECT seq,source_file,source_row,source_kind,off,length,pawn,material,cluster FROM sr ORDER BY s_rank,comp DESC,cpband,depth DESC,knodes DESC,tie,seq LIMIT ?"""
        def progress():
            return int(time.monotonic()-t0>=a.seconds)
        db.set_progress_handler(progress,10000)
        with contextlib.ExitStack() as stack:
            handles=[stack.enter_context(e["file"].open("rb")) for e in sources]
            q=stack.enter_context((out/"balanced.jsonl").open("w",encoding="utf-8"))
            for p in PHASES:
                for stm in ("white","black"):
                    want=plan["stratum"][p][stm]
                    for seq,source_idx,source_row,kind,off,length,pawn,mat,cluster in db.execute(sql,(p,stm,want)):
                        if time.monotonic()-t0>=a.seconds:raise ValueError("selection time cap")
                        f=handles[source_idx];f.seek(off);l=f.read(length);x=json.loads(l);entry=sources[source_idx]
                        if seq in selected_positions:raise AssertionError("selection duplicate")
                        selected_positions.add(seq)
                        b=chess.Board(x["fen4"]+" 0 1");s=x["strata"];cp=x["original_cp_white"];m=x["selection"]
                        comp,imbalance=compensation(s,cp)
                        x["balanced_selection"]={"source_kind":kind,"input_candidate_sha256":entry["sha"],"input_candidate_row":source_row,"global_index_row":seq,"input_candidate_byte_offset":off,"input_candidate_line_sha256":hashlib.sha256(l).hexdigest(),"upstream_report_sha256":entry["report_sha"],"material_imbalance_pawn_units":imbalance,"near_equal_unequal_material_proxy":bool(comp)}
                        q.write(canon(x)+"\n")
                        selected[(p,stm)]+=1;strat_add(after,b,cp,m,s);output_comp[str(comp)]+=1
                        output_kind[kind]+=1;strat_add(output_kind_strata[kind],b,cp,m,s)
                        selected_pawns.add(pawn);selected_material.add(mat);selected_clusters.add(cluster)
                    if selected[(p,stm)]!=want:raise AssertionError("quota selection incomplete")
        for entry in sources:
            if sha(entry["file"])!=entry["sha"] or sha(entry["report"])!=entry["report_sha"]:raise ValueError("upstream changed")
        db.close()
    except Exception as e:
        db.close()
        (out/"failure.json").write_text(canon({"status":"QUARANTINE_INCOMPLETE_ERROR","type":type(e).__name__,"indexed_candidates":n})+"\n")
        raise
    assert len(selected_positions)==plan["total"]
    report={"schema":"BT_EXT_BALANCED_QUARANTINE_V1","status":"QUARANTINE_NO_TRAINING","source_url":SOURCE,"source_version":r["source_version"],"source_locator":r["source_locator"],"source_prefix_sha256":r["source_prefix_sha256"],"input_candidate_sha256":a.input_sha,"upstream_report_sha256":a.report_sha,"input_candidates":n,"input_sources":[{k:e[k] for k in ("sha","report_sha","rows","kind_counts")} for e in sources],"premium_continuation":None if pm is None else {"report_sha256":sources[2]["report_sha"],"candidate_sha256":sources[2]["sha"],"target_reached":pm["target_reached"],"stop":pm["state"]["stop"],"raw_rows":pm["state"]["rows"],"prefix_verified":True},"input_source_kind_counts":input_kind,"output_source_kind_counts":output_kind,"input_source_kind_strata":input_kind_strata,"output_source_kind_strata":output_kind_strata,"output_cap":a.cap,"phase_mix_percent":[int(x) for x in mix.split(",")],"max_mix_without_output_cap":quota_plan(counts,n,weights),"max_40_35_25_without_output_cap":quota_plan(counts,n,WEIGHTS),"quota_plan":plan,"selected":len(selected_positions),"input_strata":before,"output_strata":after,"input_diversity":before_distinct,"output_diversity":{"pawn":len(selected_pawns),"material":len(selected_material),"cluster":len(selected_clusters)},"input_compensation_proxy":input_comp,"output_compensation_proxy":output_comp,"selection":"exact phase/feasible STM; round robin absCP+comp bins, distinct clusters first per bin, then depth+knodes; deterministic tie by SHA256 network key","output_sha256":sha(out/"balanced.jsonl"),"global_holdout_verified":False,"normalization_verified":False,"history_known":False,"trainable_rows":0,"elapsed_s":round(time.monotonic()-t0,3),"synthetic_test":a.synthetic_test}
    (out/"report.json").write_text(canon(report)+"\n")
    return report
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ("input","input-sha","report","report-sha","output"):p.add_argument("--"+x,required=True)
    p.add_argument("--cap",type=int,default=100000);p.add_argument("--seconds",type=int,default=300)
    p.add_argument("--mix",choices=tuple(MIXES),default="40,35,25")
    for x in ("recovery","recovery-sha","recovery-report","recovery-report-sha","premium-stream","premium-report","premium-report-sha"):p.add_argument("--"+x)
    a=p.parse_args();a.synthetic_test=False;print(canon(run(a)))
if __name__=="__main__":main()
