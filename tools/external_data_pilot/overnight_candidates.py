#!/usr/bin/env python3
"""Grouped dispersed frame candidate selection. Research quarantine only, no downloads."""
import argparse,collections,hashlib,json,pathlib,re,time
import chess
from pilot import select, strata, pack, key, position, canon, Rejected, SOURCE
from scale import PROFILES,profile_reason,MIB,MILLION_SOURCE
from quality_recovery import recover,phase_name,RAW_MILLION_SHA,MILLION_VERSION
from premium_stream import init_db,add_candidate,cluster_key,load_prior,pinned_json,digest,check_time
P=pathlib.Path
RECOVERY_REPORT_SHA="26935a74dc015bb8c26da4fbbeac3f46269cc831d942a0630939b7197191de2f"
PREMIUM_REPORT_SHA="c48e7714de84050d08f6f85b9759113951328c5a2005fa456b84e25699e9fd8e"
PREMIUM_CANDIDATE_SHA="55a331766ae86dd899e87e2ba2fe2cd65a29824d71ce26368b6152db0f3c81a1"
ETAG='"6b0fc34a-54046f32a"'
LM="Wed, 02 Dec 2026 07:05:46 GMT"
ARCHIVE=22553228074
BASE_PHASE={"opening_like":108824,"mid":60000,"end":25000}
TARGET={"opening_like":37500,"mid":150000,"end":62500}
MAX_FRAMES=24  # up to two 32MiB frames per each of 12 verified windows
MAX_DECODED=768*MIB
MAX_INPUT=512*MIB
MAX_ROWS=400000
MAX_NEW=100000
KINDS={"conservative","deep_without_comparable_second","stable_score_different_quiet_moves"}
def hexsha(x):return isinstance(x,str) and re.fullmatch(r"[a-f0-9]{64}",x) is not None
def num(x,lo,hi):return type(x) is int and lo<=x<=hi
def validate_manifest(m):
    if (m.get("status")!="RESEARCH_ONLY_NOT_TRAINING_ADMISSION" or m.get("source")!=MILLION_SOURCE or
        m.get("etag")!=ETAG or m.get("last_modified")!=LM or m.get("archive_size")!=ARCHIVE or m.get("prefix_excluded")!=362414080 or
        not num(m.get("candidate_bytes"),0,MAX_INPUT) or
        m.get("protected_exclusions_clear") is not False or m.get("legal_moves_verified") is not False or
        not hexsha(m.get("candidate_sha256")) or not num(m.get("candidate_rows"),0,MAX_ROWS)):
        raise ValueError("source_manifest_identity")
    frames={};decoded=compressed=expected=0
    windows=m.get("windows")
    if not isinstance(windows,list) or len(windows)>12:raise ValueError("source_windows")
    for w in windows:
        start,end=w["start"],w["end"]
        if not num(start,362414080,ARCHIVE-1) or not num(end,start,ARCHIVE-1) or end-start+1!=w["range_bytes"] or w["range_bytes"]>12*MIB or not hexsha(w["sha256"]):
            raise ValueError("source_window_range")
        compressed+=w["range_bytes"]
        window_decoded=0; prev_end=start
        for f in w["frames"]:
            off=f["source_offset"];n=f["compressed_bytes"];d=f["decoded_bytes"]
            if (not num(off,prev_end,end) or not num(n,1,12*MIB) or off+12+n+16>end+1 or
                not num(d,1,64*MIB) or not num(f["interior_rows"],0,MAX_ROWS) or
                not num(f["candidate_rows"],0,f["interior_rows"]) or not hexsha(f["frame_compressed_sha256"]) or
                not hexsha(f["frame_raw_sha256"]) or off in frames):
                raise ValueError("source_frame_identity")
            frames[off]={**f,"window_sha256":w["sha256"]}
            decoded+=d;expected+=f["candidate_rows"]
            prev_end=off+12+n;window_decoded+=d
            if window_decoded>64*MIB:raise ValueError("source_window_decoded_cap")
    if (len(frames)>MAX_FRAMES or decoded>MAX_DECODED or compressed>144*MIB or
        m["decoded_bytes"]!=decoded or m["candidate_rows"]!=expected or m["range_bytes"]!=compressed or
        not isinstance(m.get("used_frame_offsets"),list)):
        raise ValueError("source_manifest_totals")
    # Used offsets may include earlier tranches; current frame offsets must be explicitly present.
    if (any(not num(x,362414080,ARCHIVE-1) for x in m["used_frame_offsets"]) or
        len(set(m["used_frame_offsets"]))!=len(m["used_frame_offsets"]) or not set(frames).issubset(set(m["used_frame_offsets"]))):raise ValueError("source_used_offsets")
    return frames
def read_lines(path,deadline,maxbytes=MAX_INPUT,maxrows=MAX_ROWS):
    size=P(path).stat().st_size
    if size>maxbytes:raise ValueError("candidate_file_cap")
    with open(path,"rb") as f:
        for i,line in enumerate(f,1):
            check_time(deadline)
            if i>maxrows or len(line)>2*MIB or not line.endswith(b'\n'):raise ValueError("candidate_line_cap")
            yield json.loads(line)
def valid_board_row(r):
    b=chess.Board(r["fen4"]+" 0 1")
    if not b.is_valid() or position(b)!=r["fen4"] or key(pack(b,0,0)).hex()!=r["network_key"] or strata(b)!=r["strata"]:
        raise ValueError("prior_canonical_row")
    return b
def load_premium(a,db,deadline):
    if a.recovery_report_sha!=RECOVERY_REPORT_SHA:raise ValueError("pinned_recovery_required")
    phase,receipt=load_prior(a,db,deadline)
    rm=pinned_json(a.continuation_report,PREMIUM_REPORT_SHA,deadline)
    if (rm.get("schema")!="BT_EXT_PREMIUM_STREAM_V1" or rm.get("status")!="QUARANTINE_NO_TRAINING" or
        rm.get("candidate_sha256")!=PREMIUM_CANDIDATE_SHA or rm.get("new_candidates")!=46843 or
        rm.get("combined_phase")!=BASE_PHASE or rm.get("source_version")!=MILLION_VERSION or
        rm.get("target_reached") is not True or rm.get("state",{}).get("prefix_verified") is not True or
        rm.get("cluster_cap_combined")!=8 or rm.get("normalization_verified") is not False or
        rm.get("global_holdout_verified") is not False or rm.get("trainable_rows")!=0 or
        rm.get("prior_gate",{}).get("recovery_report_sha256")!=RECOVERY_REPORT_SHA):
        raise ValueError("premium_receipt_identity")
    if digest(a.continuation,deadline,MAX_INPUT)!=PREMIUM_CANDIDATE_SHA:raise ValueError("premium_candidate_digest")
    add=collections.Counter();prev=1000000
    for r in read_lines(a.continuation,deadline,maxrows=46843):
        if (r.get("source_snapshot_etag")!=ETAG.strip('"') or r.get("verified_first_million_sha256")!=RAW_MILLION_SHA or
            r.get("selection_kind")!="conservative_continuation" or not num(r.get("line"),prev+1,4718716)
            or not num(r.get("decoded_byte_offset"),488214195,1972279974) or not hexsha(r.get("raw_line_sha256"))):
            raise ValueError("premium_row_provenance")
        prev=r["line"];b=valid_board_row(r);add_candidate(db,b,r["strata"]);add[r["strata"]["phase"]]+=1
    phase.update(add)
    if add!={"mid":41521,"end":5322} or phase!=BASE_PHASE:raise ValueError("premium_phase_count")
    db.commit()
    receipt.update(continuation_report_sha256=PREMIUM_REPORT_SHA,continuation_candidate_sha256=PREMIUM_CANDIDATE_SHA,
                   continuation_rows=46843,prior_rows=193824)
    return phase,receipt
def verify_envelope(r,frames,seen,counts):
    off=r["source_offset"];f=frames.get(off)
    if not f or not num(r.get("interior_row_index"),0,f["interior_rows"]-1) or not num(r.get("decoded_row_offset"),0,f["decoded_bytes"]-1):
        raise ValueError("envelope_row_range")
    p=(off,r["interior_row_index"])
    if p in seen:raise ValueError("duplicate_source_position")
    seen.add(p);counts[off]+=1
    if counts[off]>f["candidate_rows"]:raise ValueError("envelope_count_exceeds_frame")
    if any(r.get(k)!=f[k] for k in ("frame_raw_sha256","frame_compressed_sha256","window_sha256")):
        raise ValueError("envelope_frame_binding")
    raw=r.get("raw_json")
    if not isinstance(raw,str) or not hexsha(r.get("row_sha256")):raise ValueError("envelope_raw")
    data=raw.encode("utf-8")
    if len(data)>MIB or r["decoded_row_offset"]+len(data)>=f["decoded_bytes"] or hashlib.sha256(data).hexdigest()!=r["row_sha256"]:
        raise ValueError("envelope_raw_line_sha")
    rec=json.loads(raw)
    if rec!=r.get("record") or not isinstance(rec,dict):raise ValueError("envelope_raw_record_mismatch")
    return rec
def choose(rec):
    b=chess.Board(rec["fen"]+" 0 1")
    phase=phase_name(b)
    if phase=="opening_like":raise Rejected("phase_priority_skip")
    if len(rec["fen"].split())!=4 or not b.is_valid():raise Rejected("invalid_board")
    try:
        bb,cp,m=select(rec,*PROFILES["broad"])
        why=profile_reason(bb,cp,m,PROFILES["conservative"])
        if why:raise Rejected(why)
        return "conservative",bb,cp,m
    except Rejected as e:
        # Distinct and explicit hypotheses, not a relaxation of the primary profile.
        if str(e) not in ("no_distinct_depth","unstable_move","unstable","shallow","extreme"):raise
        return recover(rec,b)
def prior_tranche(a,db,prior,used,chain,deadline):
    for path,report,pin in a.previous:
        rm=pinned_json(report,pin,deadline)
        if (rm.get("schema")!="BT_EXT_OVERNIGHT_CANDIDATES_V1" or rm.get("status")!="QUARANTINE_NO_TRAINING" or
            rm.get("trainable_rows")!=0 or rm.get("global_holdout_verified") is not False or
            rm.get("normalization_verified") is not False or rm.get("source_version")!=MILLION_VERSION or
            rm.get("base_pool_sha256")!=PREMIUM_CANDIDATE_SHA or rm.get("prior_phase")!=dict(prior) or
            rm.get("prior_tranche_reports")!=chain or not hexsha(rm.get("candidate_sha256"))):
            raise ValueError("previous_tranche_receipt")
        old=set(rm["source_frame_offsets"])
        if used.intersection(old):raise ValueError("previous_frame_overlap")
        if digest(path,deadline,MAX_INPUT)!=rm["candidate_sha256"]:raise ValueError("previous_candidate_digest")
        n=collections.Counter(); source_rows=set()
        for r in read_lines(path,deadline,maxrows=MAX_NEW):
            tup=(r.get("source_frame_offset"),r.get("source_interior_row_index"))
            if (r.get("kind") not in KINDS or tup[0] not in old or not num(tup[1],0,MAX_ROWS-1) or
                not num(r.get("source_decoded_row_offset"),0,64*MIB-1) or tup in source_rows or
                r.get("source_snapshot_etag")!=ETAG.strip('"') or
                any(not hexsha(r.get(k)) for k in ("raw_line_sha256","frame_raw_sha256","frame_compressed_sha256","window_sha256"))):
                raise ValueError("previous_row_identity")
            source_rows.add(tup)
            b=valid_board_row(r);add_candidate(db,b,r["strata"]);n[r["strata"]["phase"]]+=1
        if sum(n.values())!=rm["new_candidates"] or dict(n)!=rm["accepted_phase"]:raise ValueError("previous_candidate_count")
        prior.update(n)
        if dict(prior)!=rm["combined_phase"]:raise ValueError("previous_phase_count")
        chain.append(pin);used.update(old);db.commit()
def scan_rows(rows,frames,db,prior,q,deadline,max_new,target=TARGET):
    seen=set();counts=collections.Counter();phase=collections.Counter();kinds=collections.Counter();rejected=collections.Counter()
    byphase=collections.defaultdict(collections.Counter);n=0;stop="input_complete"
    def reached():return all(prior.get(p,0)+phase[p]>=v for p,v in target.items())
    try:
        for r in rows:
            check_time(deadline);rec=verify_envelope(r,frames,seen,counts);n+=1
            label=r.get("phase");ph="mid" if label=="middle" else "end" if label=="end" else "unknown"
            try:
                # independently verify the upstream phase; panic on mislabeled envelope.
                b=chess.Board(rec["fen"]+" 0 1")
                if phase_name(b)!=ph:raise ValueError("envelope_phase_mismatch")
            except (TypeError,KeyError,AttributeError):raise ValueError("envelope_bad_fen")
            try:
                if prior.get(ph,0)+phase[ph]>=target[ph]:raise Rejected("phase_quota_filled")
                k,b,cp,m=choose(rec)
                s=strata(b);fen,bkey=add_candidate(db,b,s)
                q.write(canon({"kind":k,"source_frame_offset":r["source_offset"],"source_interior_row_index":r["interior_row_index"],
                    "source_decoded_row_offset":r["decoded_row_offset"],"raw_line_sha256":r["row_sha256"],
                    "frame_raw_sha256":r["frame_raw_sha256"],"frame_compressed_sha256":r["frame_compressed_sha256"],
                    "window_sha256":r["window_sha256"],"source_snapshot_etag":ETAG.strip('"'),
                    "fen4":fen,"network_key":bkey.hex(),"strata":s,"original_cp_white":cp,
                    "projected_cp_stm":cp if b.turn else -cp,"selection":m})+"\n")
                phase[ph]+=1;kinds[k]+=1;byphase[ph][k]+=1
            except Rejected as e:rejected[str(e)]+=1;byphase[ph][str(e)]+=1
            except (ValueError,TypeError,KeyError,IndexError,AttributeError,UnicodeDecodeError):
                rejected["malformed_or_illegal"]+=1;byphase[ph]["malformed_or_illegal"]+=1
            if reached():stop="target_reached";break
            if sum(phase.values())>=max_new:stop="candidate_cap";break
            if n%10000==0:db.commit()
    except TimeoutError:stop="time_cap"
    if stop=="input_complete" and any(counts[x]!=f["candidate_rows"] for x,f in frames.items()):
        raise ValueError("frame_row_count_mismatch")
    if sum(phase.values())+sum(rejected.values())!=n:raise ValueError("selection_accounting")
    if sum(prior.values())+sum(phase.values())!=db.execute("SELECT COUNT(*) FROM network").fetchone()[0]:
        raise ValueError("network_accounting")
    db.commit();return phase,kinds,rejected,byphase,n,stop
def run(a):
    t0=time.monotonic()
    if not 10<=a.seconds<=900 or not 1<=a.max_new<=MAX_NEW:raise ValueError("hard_limits")
    deadline=t0+a.seconds-5
    manifest=pinned_json(a.source_report,a.source_report_sha,deadline);frames=validate_manifest(manifest)
    if P(a.source).stat().st_size!=manifest["candidate_bytes"] or digest(a.source,deadline,MAX_INPUT)!=manifest["candidate_sha256"]:raise ValueError("source_candidate_digest")
    out=P(a.output);out.mkdir(parents=True,exist_ok=False);db=init_db(out/"keys.sqlite")
    qpath=out/"quarantine.jsonl";used=set();chain=[]
    try:
        prior,base=load_premium(a,db,deadline)
        prior_tranche(a,db,prior,used,chain,deadline)
        if used.intersection(frames):raise ValueError("source_frame_overlap")
        with qpath.open("w",encoding="utf-8") as q:
            phase,kinds,rejected,byphase,n,stop=scan_rows(read_lines(a.source,deadline),frames,db,prior,q,deadline,a.max_new)
        combined=prior+phase
        report={"schema":"BT_EXT_OVERNIGHT_CANDIDATES_V1","status":"QUARANTINE_NO_TRAINING",
                "source_version":MILLION_VERSION,"source_license":"CC0-1.0","source_url":SOURCE,
                "source_manifest_sha256":a.source_report_sha,"source_candidate_sha256":manifest["candidate_sha256"],
                "source_frame_offsets":sorted(frames),"source_frame_count":len(frames),"source_decoded_bytes":manifest["decoded_bytes"],
                "source_range_bytes":manifest["range_bytes"],"source_available_rows":manifest["candidate_rows"],"processed_rows":n,
                "unprocessed_rows":manifest["candidate_rows"]-n,"prior_gate":base,"base_pool_sha256":PREMIUM_CANDIDATE_SHA,
                "prior_tranche_reports":chain,"prior_phase":dict(prior),"combined_phase":dict(combined),
                "accepted_phase":dict(phase),"accepted_kind":dict(kinds),"reject":dict(rejected),"phase_disposition":byphase,
                "new_candidates":sum(phase.values()),"candidate_sha256":digest(qpath,t0+a.seconds,MAX_INPUT),
                "goal_phase":TARGET,"remaining_by_phase":{p:max(0,v-combined.get(p,0)) for p,v in TARGET.items()},
                "stop":stop,"target_reached":stop=="target_reached","cluster_cap_combined":8,"trainable_rows":0,
                "normalization_verified":False,"global_holdout_verified":False,"history_known":False,
                "selection":"conservative prioritized per row; recovery kinds distinctly marked; no BTD export",
                "elapsed_s":round(time.monotonic()-t0,3)}
        (out/"report.json").write_text(canon(report)+"\n")
        return report
    except Exception as e:
        (out/"failure.json").write_text(canon({"status":"QUARANTINE_INCOMPLETE_ERROR","type":type(e).__name__,"reason":str(e),"trainable_rows":0})+"\n")
        raise
    finally:db.close()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ("base","base-report","recovery","recovery-report","recovery-report-sha","continuation","continuation-report",
              "source","source-report","source-report-sha","output"):p.add_argument("--"+x,required=True)
    p.add_argument("--previous",nargs=3,action="append",default=[],metavar=("CANDIDATES","REPORT","REPORT_SHA"))
    p.add_argument("--seconds",type=int,default=880);p.add_argument("--max-new",type=int,default=MAX_NEW)
    print(canon(run(p.parse_args())))
if __name__=="__main__":main()
