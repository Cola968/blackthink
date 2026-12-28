#!/usr/bin/env python3
"""Challenge selection bias on pinned 100k or 1M public Lichess prefixes.
No downloads, no training or BTD export. Recovery strata are heuristic hypotheses.
"""
import argparse, collections, contextlib, hashlib, json, pathlib, sqlite3, time
import chess
from pilot import select, strata, pack, key, position, canon, sha, Rejected, SOURCE
from scale import input_chunks, strat_add, MIB, bounded_source_hash
P=pathlib.Path
RAW_SHA="db4629ff79d9dd517f5de5024246eafd6f1d18cadb1403efc624de1a9138f075"
RAW_MILLION_SHA="541d29a6b90e969f85d31608eb82ef3676fea020a50893b3472e40af4bd8ca9a"
BASE_MILLION_REPORT_SHA="7d66a9818bf5d9ecc7c2055b3839284b6552fddd3f7a462a5bee35871282eeb5"
BASE_MILLION_CANDIDATE_SHA="5897d4a0dedfeb3d39638e818ffcc3a6fdf36a160bea2df69662cd12eca89b30"
MILLION_VERSION="HTTP Last-Modified 2026-12-02; ETag 6b0fc34a-54046f32a"
PHASES=("opening_like","mid","end")
def phase_name(b):
    units=b.knights.bit_count()+b.bishops.bit_count()+2*b.rooks.bit_count()+4*b.queens.bit_count()
    return "opening_like" if units>=18 else "mid" if units>=8 else "end"
def balanced_quota_15_60_25(phases):
    k=min(phases.get(p,0)//n for p,n in zip(PHASES,(3,12,5)))
    return {"total":20*k,"quotas":dict(zip(PHASES,(3*k,12*k,5*k)))}
def parse_board(row):
    if len(row["fen"].split())!=4:raise Rejected("not_fen4")
    b=chess.Board(row["fen"]+" 0 1")
    if not b.is_valid():raise Rejected("illegal_or_terminal_or_check")
    return b
def balanced_quota(phases):
    # Exact integer 40:35:25 mixture, 20-record blocks: 8:7:5.
    k=min(phases.get(p,0)//n for p,n in zip(PHASES,(8,7,5)))
    return {"total":20*k,"quotas":dict(zip(PHASES,(8*k,7*k,5*k)))}
def quiet_legal(b,p,max_cp=600):
    if "mate" in p or type(p.get("cp")) is not int:raise Rejected("mate_or_missing_cp")
    cp=p["cp"]
    if abs(cp)>max_cp:raise Rejected("extreme")
    moves=p["line"].split()
    if not 1<=len(moves)<=256:raise Rejected("missing_or_long_pv")
    m=b.parse_uci(moves[0])
    if b.is_capture(m) or m.promotion or b.gives_check(m):raise Rejected("tactical_best")
    replay=b.copy()
    for u in moves:replay.push(replay.parse_uci(u))
    return cp,m
def recover(row,b=None):
    if b is None:b=parse_board(row)
    if b.is_check() or b.is_game_over():raise Rejected("illegal_or_terminal_or_check")
    ranked=sorted(enumerate(row["evals"]),key=lambda x:-x[1]["depth"])
    if not ranked:raise Rejected("missing_eval")
    i,e=ranked[0]
    if type(e["depth"]) is not int or type(e["knodes"]) is not int or e["depth"]<22 or e["knodes"]<100:raise Rejected("shallow")
    p=e["pvs"][0];cp,m=quiet_legal(b,p)
    low=[(j,x) for j,x in ranked[1:] if x["depth"]<e["depth"] and x["depth"]>=18]
    meta={"eval_index":i,"pv_index":0,"depth":e["depth"],"knodes":e["knodes"],"pv":p["line"]}
    if not low:
        if e["depth"]<35 or e["knodes"]<5000:raise Rejected("single_not_deep_enough")
        meta.update(comparison_eval=None,comparison_depth=None,comparison_cp=None,comparison_pv=None)
        return "deep_without_comparable_second",b,cp,meta
    j,x=low[0];p2=x["pvs"][0];cp2,m2=quiet_legal(b,p2)
    if abs(cp-cp2)>35:raise Rejected("unstable_score")
    if m==m2:raise Rejected("already_conservative_shape")
    meta.update(comparison_eval=j,comparison_depth=x["depth"],comparison_cp=cp2,comparison_pv=p2["line"])
    return "stable_score_different_quiet_moves",b,cp,meta
def run(a):
    t0=time.monotonic();src=P(a.input);base=P(a.base);out=P(a.output)
    stage=getattr(a,"stage","100k")
    if stage not in ("100k","million"):raise ValueError("unknown stage")
    million=stage=="million"
    rows=1000000 if million else 100000
    maxb=(2048 if million else 256)*MIB
    base_maxb=(2048 if million else 128)*MIB
    phase_target=getattr(a,"phase_target",None) or ("mid-end" if million else "all")
    if phase_target not in ("all","mid-end") or (not million and phase_target!="all"):raise ValueError("phase policy")
    if not 1<=a.seconds<=(600 if million else 300) or not 1<=a.cluster_cap<=100:raise ValueError("limits")
    if src.stat().st_size>maxb or base.stat().st_size>base_maxb:raise ValueError("file caps")
    if million and not a.synthetic_test and (a.source_sha!=RAW_MILLION_SHA or a.base_sha!=BASE_MILLION_CANDIDATE_SHA
        or a.base_report_sha!=BASE_MILLION_REPORT_SHA or a.base_rows!=129641 or a.source_version!=MILLION_VERSION):
        raise ValueError("million stage requires exact completed cohort and source")
    if not million and a.source_sha!=RAW_SHA and not a.synthetic_test:raise ValueError("source exact pinned 100k prefix required")
    if million:
        for path,cap,digest in ((src,maxb,a.source_sha),(base,base_maxb,a.base_sha)):
            h,nbytes=bounded_source_hash(path,cap,t0,a.seconds)
            if h!=digest or nbytes!=path.stat().st_size:raise ValueError("source/base digest or size mismatch")
    elif sha(src)!=a.source_sha or sha(base)!=a.base_sha:raise ValueError("source/base digest mismatch")
    if not isinstance(a.source_version,str) or not a.source_version.strip():raise ValueError("observed source version required")
    base_report=P(a.base_report)
    if base_report.stat().st_size>4*MIB or sha(base_report)!=a.base_report_sha:raise ValueError("base report digest mismatch")
    bm=json.loads(base_report.read_text())
    if (bm.get("schema")!="BT_EXT_SCALE_PREFIX_V1" or bm.get("status")!="QUARANTINE_NO_TRAINING" or bm.get("source_prefix_sha256")!=a.source_sha or bm.get("candidate_sha256")!=a.base_sha or bm.get("candidate_rows")!=a.base_rows or bm.get("source_version")!=a.source_version or not bm.get("source_locator") or bm.get("source_url")!=SOURCE or bm.get("trainable_rows")!=0):
        raise ValueError("base report source/version/candidate mismatch")
    if not a.synthetic_test and (bm.get("raw_complete_rows")!=rows or bm.get("target_reached") is not True or bm.get("stop")!="row_cap"):
        raise ValueError("base report incomplete")
    if million and not a.synthetic_test and (bm.get("stage")!="million" or bm.get("row_target")!=rows or bm.get("compression")!="plain"
        or bm.get("source_prefix_file_bytes")!=src.stat().st_size or bm.get("global_holdout_verified") is not False
        or bm.get("normalization_verified") is not False or bm.get("cluster_cap")!=a.cluster_cap
        or bm.get("prior_prefix_gate",{}).get("verified_prefix_rows")!=100000):
        raise ValueError("million base report has wrong identity or quarantine gate")
    scan_seconds=a.seconds-min(5.0,a.seconds/20) if million else a.seconds
    if time.monotonic()-t0>=scan_seconds:raise ValueError("preflight time cap")
    if out.exists():raise ValueError("refuse overwrite")
    out.mkdir(parents=True)
    db=sqlite3.connect(out/"keys.sqlite")
    db.execute("CREATE TABLE ident(fen TEXT PRIMARY KEY) WITHOUT ROWID")
    db.execute("CREATE TABLE network(k BLOB PRIMARY KEY) WITHOUT ROWID")
    db.execute("CREATE TABLE clusters(k TEXT PRIMARY KEY,n INTEGER NOT NULL) WITHOUT ROWID")
    db.execute("CREATE TABLE shapes(kind TEXT,k TEXT,PRIMARY KEY(kind,k)) WITHOUT ROWID")
    db.execute("CREATE TABLE material(kind TEXT,k TEXT,PRIMARY KEY(kind,k)) WITHOUT ROWID")
    base_phase=collections.Counter();base_count=0;counts=collections.Counter()
    raw_recovery=collections.Counter();reject=collections.Counter();by_kind=collections.defaultdict(collections.Counter)
    raw_phase=collections.Counter();reject_by_phase=collections.defaultdict(collections.Counter)
    disposition_by_phase=collections.defaultdict(collections.Counter)
    raw_stats=collections.defaultdict(lambda:collections.defaultdict(collections.Counter));after=collections.defaultdict(lambda:collections.defaultdict(collections.Counter))
    state={"decoded_bytes":0,"trailing_partial_bytes":None,"stop":None};n=0
    inc=lambda k:db.execute("INSERT INTO clusters VALUES(?,1) ON CONFLICT(k) DO UPDATE SET n=n+1",(k,))
    try:
        with base.open("rb") as f:
            for l in f:
                if time.monotonic()-t0>=scan_seconds:raise ValueError("base verification time cap")
                if len(l)>MIB:raise ValueError("base row byte cap")
                r=json.loads(l)
                if r.get("source_prefix_sha256")!=a.source_sha:raise ValueError("base source mismatch")
                b=chess.Board(r["fen4"]+" 0 1");s=strata(b);k=key(pack(b,0,0));fen=position(b)
                if not b.is_valid() or k.hex()!=r["network_key"] or fen!=r["fen4"] or s!=r["strata"]:raise ValueError("base canonical row mismatch")
                db.execute("INSERT INTO ident VALUES(?)",(fen,));db.execute("INSERT INTO network VALUES(?)",(k,))
                cluster=canon([s["material"],s["pawn_structure"]]);inc(cluster)
                base_phase[s["phase"]]+=1;base_count+=1
                if base_count>rows:raise ValueError("base rows cap")
        if base_count!=a.base_rows:raise ValueError("base row count mismatch")
        if not a.synthetic_test and base_count!=(129641 if million else 17754):raise ValueError("base cohort exact count required")
        if million and not a.synthetic_test and dict(base_phase)!=bm["candidate_strata"]["phase"]:raise ValueError("base phase count mismatch")
        if db.execute("SELECT max(n) FROM clusters").fetchone()[0] is not None and db.execute("SELECT max(n) FROM clusters").fetchone()[0]>a.cluster_cap:
            raise ValueError("base cluster cap exceeded")
        db.commit()
        with src.open("rb") as f,(out/"quarantine.jsonl").open("w",encoding="utf-8") as q:
            chunks=input_chunks(f,False,maxb,state,t0,scan_seconds)
            with contextlib.closing(chunks):
                for offset,line in chunks:
                    if time.monotonic()-t0>=scan_seconds:state["stop"]="time_cap";break
                    n+=1
                    phase="unknown"
                    try:
                        r=json.loads(line)
                        if million:
                            b=parse_board(r);phase=phase_name(b)
                            if phase_target=="mid-end" and phase=="opening_like":raise Rejected("phase_priority_skip")
                            kind,b,cp,m=recover(r,b)
                        else:
                            kind,b,cp,m=recover(r)
                        s=strata(b);k=key(pack(b,0,0));fen=position(b)
                        phase=s["phase"]
                        raw_recovery[kind]+=1
                        strat_add(raw_stats[kind],b,cp,m,s)
                        cluster=canon([s["material"],s["pawn_structure"]])
                        c=db.execute("SELECT n FROM clusters WHERE k=?",(cluster,)).fetchone()
                        if db.execute("SELECT 1 FROM ident WHERE fen=?",(fen,)).fetchone():
                            by_kind[kind]["exact_fen4_overlap"]+=1;disposition_by_phase[phase]["exact_fen4_overlap"]+=1
                        elif db.execute("SELECT 1 FROM network WHERE k=?",(k,)).fetchone():
                            by_kind[kind]["network_overlap"]+=1;disposition_by_phase[phase]["network_overlap"]+=1
                        elif c and c[0]>=a.cluster_cap:
                            by_kind[kind]["cluster_cap"]+=1;disposition_by_phase[phase]["cluster_cap"]+=1
                        else:
                            db.execute("INSERT INTO ident VALUES(?)",(fen,));db.execute("INSERT INTO network VALUES(?)",(k,));inc(cluster)
                            db.execute("INSERT OR IGNORE INTO shapes VALUES(?,?)",(kind,canon(s["pawn_structure"])))
                            db.execute("INSERT OR IGNORE INTO material VALUES(?,?)",(kind,canon(s["material"])))
                            counts[kind]+=1;by_kind[kind]["candidate"]+=1;disposition_by_phase[phase]["candidate"]+=1
                            strat_add(after[kind],b,cp,m,s)
                            q.write(canon({"recovery_kind":kind,"line":n,"decoded_byte_offset":offset,"raw_line_sha256":hashlib.sha256(line).hexdigest(),"source_prefix_sha256":a.source_sha,"fen4":fen,"network_key":k.hex(),"original_cp_white":cp,"projected_cp_stm":cp if b.turn else -cp,"strata":s,"selection":m})+"\n")
                    except Rejected as e:
                        reject[str(e)]+=1;reject_by_phase[phase][str(e)]+=1
                    except (ValueError,TypeError,KeyError,IndexError,AttributeError,UnicodeDecodeError):
                        reject["malformed_or_illegal"]+=1;reject_by_phase[phase]["malformed_or_illegal"]+=1
                    raw_phase[phase]+=1
                    if n%10000==0:db.commit()
                    if n>=rows:state["stop"]="row_cap";break
        db.commit()
        assert base_count+sum(counts.values())==db.execute("SELECT count(*) FROM network").fetchone()[0]==db.execute("SELECT count(*) FROM ident").fetchone()[0]
        diversity={kind:{table:db.execute(f"SELECT count(*) FROM {table} WHERE kind=?",(kind,)).fetchone()[0] for table in ("shapes","material")} for kind in raw_recovery}
        db.close()
    except Exception as e:
        db.close()
        (out/"failure.json").write_text(canon({"status":"QUARANTINE_INCOMPLETE_ERROR","type":type(e).__name__,"raw_rows":n})+"\n")
        raise
    combined=base_phase.copy()
    for kind in after: combined.update(after[kind]["phase"])
    assert n==sum(raw_recovery.values())+sum(reject.values())
    for k in raw_recovery:assert raw_recovery[k]==sum(by_kind[k].values())
    report={"schema":"BT_EXT_RECOVERY_V1","status":"QUARANTINE_NO_TRAINING","source_url":SOURCE,"source_version":a.source_version,"source_locator":bm.get("source_locator"),"source_prefix_sha256":a.source_sha,"base_report_sha256":a.base_report_sha,"base_candidate_sha256":a.base_sha,"base_rows":base_count,"base_phase":dict(base_phase),"raw_rows":n,"stop":state["stop"],"decoded_bytes":state["decoded_bytes"],"stage_complete":n==rows and state["stop"]=="row_cap" and not a.synthetic_test,"raw_recovery_hypotheses":dict(raw_recovery),"candidate_rows_by_kind":dict(counts),"raw_recovery_strata":raw_stats,"candidate_strata":after,"diversity":diversity,"raw_reject":dict(reject),"candidate_disposition":by_kind,"combined_phase":dict(combined),"base_balanced_quota_40_35_25":balanced_quota(base_phase),"combined_balanced_quota_40_35_25":balanced_quota(combined),"cluster_cap_combined":a.cluster_cap,"candidate_sha256":sha(out/"quarantine.jsonl"),"global_holdout_verified":False,"normalization_verified":False,"trainable_rows":0,"elapsed_s":round(time.monotonic()-t0,3),"synthetic_test":a.synthetic_test}
    if million:
        for phase in raw_phase:
            assert raw_phase[phase]==sum(reject_by_phase[phase].values())+sum(disposition_by_phase[phase].values())
        report.update(stage=stage,row_target=rows,phase_target=phase_target,raw_phase=raw_phase,
                      raw_reject_by_phase=reject_by_phase,candidate_disposition_by_phase=disposition_by_phase,
                      base_balanced_quota_15_60_25=balanced_quota_15_60_25(base_phase),
                      combined_balanced_quota_15_60_25=balanced_quota_15_60_25(combined),
                      time_cap_seconds=a.seconds,input_cap_bytes=maxb,decoded_cap_bytes=maxb)
    (out/"report.json").write_text(canon(report)+"\n")
    return report
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ("input","output","source-sha","source-version","base","base-sha","base-report","base-report-sha"):p.add_argument("--"+x,required=True)
    p.add_argument("--stage",choices=("100k","million"),default="100k")
    p.add_argument("--phase-target",choices=("all","mid-end"))
    p.add_argument("--base-rows",type=int,default=17754);p.add_argument("--seconds",type=int,default=300)
    p.add_argument("--cluster-cap",type=int,default=8)
    # No CLI override of exact real prefix identity. Synthetic test API only.
    a=p.parse_args();a.synthetic_test=False;print(canon(run(a)))
if __name__=="__main__":main()
