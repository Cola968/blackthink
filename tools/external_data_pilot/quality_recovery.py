#!/usr/bin/env python3
"""Challenge selection bias on the existing bounded public Lichess 100k prefix only.
No downloads, no training or BTD export. Recovery strata are heuristic hypotheses.
"""
import argparse, collections, contextlib, hashlib, json, pathlib, sqlite3, time
import chess
from pilot import select, strata, pack, key, position, canon, sha, Rejected, SOURCE
from scale import input_chunks, strat_add, MIB
P=pathlib.Path
RAW_SHA="db4629ff79d9dd517f5de5024246eafd6f1d18cadb1403efc624de1a9138f075"
PHASES=("opening_like","mid","end")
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
def recover(row):
    if len(row["fen"].split())!=4:raise Rejected("not_fen4")
    b=chess.Board(row["fen"]+" 0 1")
    if not b.is_valid() or b.is_check() or b.is_game_over():raise Rejected("illegal_or_terminal_or_check")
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
    if not 1<=a.seconds<=300 or not 1<=a.cluster_cap<=100:raise ValueError("limits")
    if src.stat().st_size>256*MIB or base.stat().st_size>128*MIB:raise ValueError("file caps")
    if sha(src)!=a.source_sha or (a.source_sha!=RAW_SHA and not a.synthetic_test):raise ValueError("source exact pinned 100k prefix required")
    if sha(base)!=a.base_sha:raise ValueError("base digest mismatch")
    if not isinstance(a.source_version,str) or not a.source_version.strip():raise ValueError("observed source version required")
    base_report=P(a.base_report)
    if base_report.stat().st_size>4*MIB or sha(base_report)!=a.base_report_sha:raise ValueError("base report digest mismatch")
    bm=json.loads(base_report.read_text())
    if (bm.get("schema")!="BT_EXT_SCALE_PREFIX_V1" or bm.get("status")!="QUARANTINE_NO_TRAINING" or bm.get("source_prefix_sha256")!=a.source_sha or bm.get("candidate_sha256")!=a.base_sha or bm.get("candidate_rows")!=a.base_rows or bm.get("source_version")!=a.source_version or not bm.get("source_locator") or bm.get("source_url")!=SOURCE or bm.get("trainable_rows")!=0):
        raise ValueError("base report source/version/candidate mismatch")
    if not a.synthetic_test and (bm.get("raw_complete_rows")!=100000 or bm.get("target_reached") is not True or bm.get("stop")!="row_cap"):
        raise ValueError("base report incomplete")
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
    raw_stats=collections.defaultdict(lambda:collections.defaultdict(collections.Counter));after=collections.defaultdict(lambda:collections.defaultdict(collections.Counter))
    state={"decoded_bytes":0,"trailing_partial_bytes":None,"stop":None};n=0
    inc=lambda k:db.execute("INSERT INTO clusters VALUES(?,1) ON CONFLICT(k) DO UPDATE SET n=n+1",(k,))
    try:
        with base.open("rb") as f:
            for l in f:
                if time.monotonic()-t0>=a.seconds:raise ValueError("base verification time cap")
                r=json.loads(l)
                if r.get("source_prefix_sha256")!=a.source_sha:raise ValueError("base source mismatch")
                b=chess.Board(r["fen4"]+" 0 1");s=strata(b);k=key(pack(b,0,0));fen=position(b)
                if not b.is_valid() or k.hex()!=r["network_key"] or fen!=r["fen4"] or s!=r["strata"]:raise ValueError("base canonical row mismatch")
                db.execute("INSERT INTO ident VALUES(?)",(fen,));db.execute("INSERT INTO network VALUES(?)",(k,))
                cluster=canon([s["material"],s["pawn_structure"]]);inc(cluster)
                base_phase[s["phase"]]+=1;base_count+=1
                if base_count>100000:raise ValueError("base rows cap")
        if base_count!=a.base_rows:raise ValueError("base row count mismatch")
        if not a.synthetic_test and base_count!=17754:raise ValueError("base cohort exact 17754 required")
        db.commit()
        with src.open("rb") as f,(out/"quarantine.jsonl").open("w",encoding="utf-8") as q:
            chunks=input_chunks(f,False,256*MIB,state,t0,a.seconds)
            with contextlib.closing(chunks):
                for offset,line in chunks:
                    if time.monotonic()-t0>=a.seconds:state["stop"]="time_cap";break
                    n+=1
                    try:
                        r=json.loads(line)
                        kind,b,cp,m=recover(r);s=strata(b);k=key(pack(b,0,0));fen=position(b)
                        raw_recovery[kind]+=1
                        strat_add(raw_stats[kind],b,cp,m,s)
                        cluster=canon([s["material"],s["pawn_structure"]])
                        c=db.execute("SELECT n FROM clusters WHERE k=?",(cluster,)).fetchone()
                        if db.execute("SELECT 1 FROM ident WHERE fen=?",(fen,)).fetchone():by_kind[kind]["exact_fen4_overlap"]+=1
                        elif db.execute("SELECT 1 FROM network WHERE k=?",(k,)).fetchone():by_kind[kind]["network_overlap"]+=1
                        elif c and c[0]>=a.cluster_cap:by_kind[kind]["cluster_cap"]+=1
                        else:
                            db.execute("INSERT INTO ident VALUES(?)",(fen,));db.execute("INSERT INTO network VALUES(?)",(k,));inc(cluster)
                            db.execute("INSERT OR IGNORE INTO shapes VALUES(?,?)",(kind,canon(s["pawn_structure"])))
                            db.execute("INSERT OR IGNORE INTO material VALUES(?,?)",(kind,canon(s["material"])))
                            counts[kind]+=1;by_kind[kind]["candidate"]+=1
                            strat_add(after[kind],b,cp,m,s)
                            q.write(canon({"recovery_kind":kind,"line":n,"decoded_byte_offset":offset,"raw_line_sha256":hashlib.sha256(line).hexdigest(),"source_prefix_sha256":a.source_sha,"fen4":fen,"network_key":k.hex(),"original_cp_white":cp,"projected_cp_stm":cp if b.turn else -cp,"strata":s,"selection":m})+"\n")
                    except Rejected as e:reject[str(e)]+=1
                    except (ValueError,TypeError,KeyError,IndexError,AttributeError,UnicodeDecodeError):reject["malformed_or_illegal"]+=1
                    if n%10000==0:db.commit()
                    if n>=100000:state["stop"]="row_cap";break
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
    report={"schema":"BT_EXT_RECOVERY_V1","status":"QUARANTINE_NO_TRAINING","source_url":SOURCE,"source_version":a.source_version,"source_locator":bm.get("source_locator"),"source_prefix_sha256":a.source_sha,"base_report_sha256":a.base_report_sha,"base_candidate_sha256":a.base_sha,"base_rows":base_count,"base_phase":dict(base_phase),"raw_rows":n,"stop":state["stop"],"decoded_bytes":state["decoded_bytes"],"stage_complete":n==100000 and state["stop"]=="row_cap" and not a.synthetic_test,"raw_recovery_hypotheses":dict(raw_recovery),"candidate_rows_by_kind":dict(counts),"raw_recovery_strata":raw_stats,"candidate_strata":after,"diversity":diversity,"raw_reject":dict(reject),"candidate_disposition":by_kind,"combined_phase":dict(combined),"base_balanced_quota_40_35_25":balanced_quota(base_phase),"combined_balanced_quota_40_35_25":balanced_quota(combined),"cluster_cap_combined":a.cluster_cap,"candidate_sha256":sha(out/"quarantine.jsonl"),"global_holdout_verified":False,"normalization_verified":False,"trainable_rows":0,"elapsed_s":round(time.monotonic()-t0,3),"synthetic_test":a.synthetic_test}
    (out/"report.json").write_text(canon(report)+"\n")
    return report
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ("input","output","source-sha","source-version","base","base-sha","base-report","base-report-sha"):p.add_argument("--"+x,required=True)
    p.add_argument("--base-rows",type=int,default=17754);p.add_argument("--seconds",type=int,default=300)
    p.add_argument("--cluster-cap",type=int,default=8)
    # No CLI override of exact real prefix identity. Synthetic test API only.
    a=p.parse_args();a.synthetic_test=False;print(canon(run(a)))
if __name__=="__main__":main()
