#!/usr/bin/env python3
"""Targeted, strictly bounded official CC0 Lichess continuation. Quarantine only."""
import argparse, collections, contextlib, hashlib, io, json, pathlib, re, sqlite3, time
from email.utils import parsedate_to_datetime
import chess
from pilot import select, strata, pack, key, position, canon, Rejected, SOURCE
from scale import PROFILES, profile_reason, MIB, MILLION_SOURCE
from quality_recovery import (phase_name, RAW_MILLION_SHA, BASE_MILLION_REPORT_SHA,
    BASE_MILLION_CANDIDATE_SHA, MILLION_VERSION)
P=pathlib.Path
PREFIX_ROWS=1_000_000
PREFIX_BYTES=488_214_195
ETAG='6b0fc34a-54046f32a'
DATE='2026-12-02'
QUOTAS={'opening_like':15000,'mid':60000,'end':25000}
CAP_ROWS=5_000_000
CAP_COMPRESSED=512*MIB
CAP_DECODED=3072*MIB
CAP_SECONDS=900
CAP_NEW=100000
def check_time(deadline):
    if time.monotonic()>=deadline:raise TimeoutError("time_cap")
def digest(p,deadline,limit):
    h=hashlib.sha256(); n=0
    with open(p,'rb') as f:
        for chunk in iter(lambda:f.read(65536),b''):
            check_time(deadline);n+=len(chunk)
            if n>limit:raise ValueError("pinned_file_cap")
            h.update(chunk)
    return h.hexdigest()
def pinned_json(p,want,deadline):
    if digest(p,deadline,4*MIB)!=want:raise ValueError("report_digest")
    return json.loads(P(p).read_bytes())
def init_db(path):
    d=sqlite3.connect(path)
    d.execute("CREATE TABLE ident(fen TEXT PRIMARY KEY) WITHOUT ROWID")
    d.execute("CREATE TABLE network(k BLOB PRIMARY KEY) WITHOUT ROWID")
    d.execute("CREATE TABLE clusters(k TEXT PRIMARY KEY,n INTEGER NOT NULL) WITHOUT ROWID")
    return d
def cluster_key(s):return canon([s['material'],s['pawn_structure']])
def add_candidate(db,b,s,cap=8):
    f=position(b);k=key(pack(b,0,0));c=cluster_key(s)
    if db.execute("SELECT 1 FROM ident WHERE fen=?",(f,)).fetchone():raise Rejected("exact_fen4_duplicate")
    if db.execute("SELECT 1 FROM network WHERE k=?",(k,)).fetchone():raise Rejected("network_duplicate")
    prev=db.execute("SELECT n FROM clusters WHERE k=?",(c,)).fetchone()
    if prev and prev[0]>=cap:raise Rejected("cluster_cap")
    db.execute("INSERT INTO ident VALUES(?)",(f,))
    db.execute("INSERT INTO network VALUES(?)",(k,))
    db.execute("INSERT INTO clusters VALUES(?,1) ON CONFLICT(k) DO UPDATE SET n=n+1",(c,))
    return f,k
def load_candidates(db,path,pin,rows,expected_phase,deadline,recovery=False):
    if digest(path,deadline,512*MIB)!=pin:raise ValueError("candidate_digest")
    counts=collections.Counter();n=0
    with open(path,'rb') as f:
        for line in f:
            check_time(deadline);n+=1
            if len(line)>MIB or not line.endswith(b'\n') or n>rows:raise ValueError("candidate_row_cap")
            r=json.loads(line)
            if r.get("source_prefix_sha256")!=RAW_MILLION_SHA:raise ValueError("candidate_source")
            if recovery and r.get("recovery_kind") not in ("deep_without_comparable_second","stable_score_different_quiet_moves"):
                raise ValueError("unexpected recovery kind")
            b=chess.Board(r['fen4']+" 0 1");s=strata(b)
            if not b.is_valid() or position(b)!=r['fen4'] or key(pack(b,0,0)).hex()!=r['network_key'] or s!=r['strata']:
                raise ValueError("candidate_canonical_identity")
            add_candidate(db,b,s);counts[s['phase']]+=1
    if n!=rows or dict(counts)!=expected_phase:raise ValueError("candidate_count_or_phase_mismatch")
    db.commit();return counts
def load_prior(a,db,deadline):
    bm=pinned_json(a.base_report,BASE_MILLION_REPORT_SHA,deadline)
    if (bm.get("schema")!="BT_EXT_SCALE_PREFIX_V1" or bm.get("status")!="QUARANTINE_NO_TRAINING" or
        bm.get("source_prefix_sha256")!=RAW_MILLION_SHA or bm.get("source_prefix_file_bytes")!=PREFIX_BYTES or
        bm.get("source_version")!=MILLION_VERSION or bm.get("candidate_sha256")!=BASE_MILLION_CANDIDATE_SHA or
        bm.get("candidate_rows")!=129641 or bm.get("raw_complete_rows")!=PREFIX_ROWS or
        bm.get("target_reached") is not True or bm.get("stop")!="row_cap" or bm.get("cluster_cap")!=8 or
        bm.get("source_url")!=SOURCE or bm.get("source_license")!="CC0-1.0" or bm.get("trainable_rows")!=0 or
        bm.get("normalization_verified") is not False or bm.get("global_holdout_verified") is not False):
        raise ValueError("prior_cohort_identity")
    phase=load_candidates(db,a.base,BASE_MILLION_CANDIDATE_SHA,129641,bm["candidate_strata"]["phase"],deadline)
    receipt={"base_report_sha256":BASE_MILLION_REPORT_SHA,"base_candidate_sha256":BASE_MILLION_CANDIDATE_SHA,
             "base_rows":sum(phase.values()),"recovery_included":False}
    if a.recovery:
        rm=pinned_json(a.recovery_report,a.recovery_report_sha,deadline)
        if (rm.get("schema")!="BT_EXT_RECOVERY_V1" or rm.get("status")!="QUARANTINE_NO_TRAINING" or
            rm.get("source_prefix_sha256")!=RAW_MILLION_SHA or rm.get("base_report_sha256")!=BASE_MILLION_REPORT_SHA or
            rm.get("base_candidate_sha256")!=BASE_MILLION_CANDIDATE_SHA or rm.get("source_version")!=MILLION_VERSION or
            rm.get("stage_complete") is not True or rm.get("stage")!="million" or rm.get("raw_rows")!=PREFIX_ROWS or
            rm.get("cluster_cap_combined")!=8 or rm.get("trainable_rows")!=0 or
            rm.get("global_holdout_verified") is not False or rm.get("normalization_verified") is not False):
            raise ValueError("recovery_cohort_identity")
        p=collections.Counter()
        for v in rm['candidate_strata'].values():p.update(v['phase'])
        rows=sum(rm['candidate_rows_by_kind'].values())
        if rows!=sum(p.values()) or rows>100000:raise ValueError("recovery_count")
        phase.update(load_candidates(db,a.recovery,rm["candidate_sha256"],rows,dict(p),deadline,True))
        if dict(phase)!=rm["combined_phase"]:raise ValueError("recovery_combined_phase")
        receipt.update(recovery_included=True,recovery_report_sha256=a.recovery_report_sha,
                       recovery_candidate_sha256=rm["candidate_sha256"],recovery_rows=rows)
    return phase,receipt
class BoundedHTTP(io.RawIOBase):
    def __init__(self,resp,cap,deadline):
        self.resp=resp;self.cap=cap;self.deadline=deadline;self.received=0;self.sha=hashlib.sha256()
    def readable(self):return True
    def readinto(self,b):
        check_time(self.deadline)
        n=min(len(b),self.cap-self.received,65536)
        if n<=0:return 0
        data=self.resp.read(n)
        if len(data)>n:raise ValueError("compressed_cap")
        b[:len(data)]=data;self.received+=len(data);self.sha.update(data)
        return len(data)
def open_http(cap,deadline):
    import urllib.request
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):return None
    check_time(deadline)
    req=urllib.request.Request(MILLION_SOURCE,headers={"Range":f"bytes=0-{cap-1}","Accept-Encoding":"identity","If-Range":'"'+ETAG+'"'},method="GET")
    r=urllib.request.build_opener(NoRedirect()).open(req,timeout=8)
    try:
        if r.status!=206:raise ValueError("exact_HTTP_206_required")
        cr=r.headers.get("Content-Range","")
        m=re.fullmatch(r"bytes 0-(\d+)/(\d+)",cr)
        if not m or int(m.group(1))+1!=cap or int(m.group(2))<cap:raise ValueError("HTTP_range_mismatch")
        length=r.headers.get("Content-Length")
        if length is not None and (not length.isdecimal() or int(length)!=cap):raise ValueError("HTTP_length_mismatch")
        etag=r.headers.get("ETag","")
        date=r.headers.get("Last-Modified","")
        if etag.strip('"')!=ETAG or parsedate_to_datetime(date).date().isoformat()!=DATE:raise ValueError("HTTP_snapshot_mismatch")
        if r.headers.get("Content-Encoding","identity").lower()!="identity":raise ValueError("HTTP_encoding_mismatch")
        return r,{"url":MILLION_SOURCE,"etag":etag,"last_modified":date,"content_range":cr,
                  "content_length":None if length is None else int(length),"application_read_cap":cap}
    except BaseException:r.close();raise
def lines(stream,decoded_cap,state,deadline):
    buf=bytearray();offset=0
    while state["decoded_received"]<decoded_cap:
        check_time(deadline)
        data=stream.read(min(65536,decoded_cap-state["decoded_received"]))
        if not data:
            state["stop"]="stream_end";break
        state["decoded_received"]+=len(data);buf.extend(data)
        start=0
        while True:
            end=buf.find(b'\n',start)
            if end<0:break
            line=bytes(buf[start:end+1])
            if len(line)>MIB:raise ValueError("raw_line_cap")
            yield offset,line
            offset+=len(line);start=end+1
        del buf[:start]
        if len(buf)>MIB:raise ValueError("raw_line_cap")
    if state["stop"] is None:state["stop"]="decoded_cap"
    state["trailing_partial_bytes"]=len(buf)
def scan(stream,db,q,prior,state,deadline,rows_cap,decoded_cap,new_cap,
         prefix_rows=PREFIX_ROWS,prefix_bytes=PREFIX_BYTES,prefix_sha=RAW_MILLION_SHA,quotas=QUOTAS):
    prefix=hashlib.sha256(); consumed=hashlib.sha256();count=collections.Counter();reject=collections.Counter();rawphase=collections.Counter()
    state.update(rows=0,decoded_consumed=0,prefix_verified=False,decoded_received=0,stop=None,trailing_partial_bytes=None)
    def reached():return all(prior.get(p,0)+count[p]>=v for p,v in quotas.items())
    try:
        for offset,line in lines(stream,decoded_cap,state,deadline):
            check_time(deadline);state["rows"]+=1;n=state["rows"]
            if offset!=state["decoded_consumed"]:raise ValueError("decoded_offset_discontinuity")
            state["decoded_consumed"]+=len(line);consumed.update(line)
            if n<=prefix_rows:
                prefix.update(line)
                if n==prefix_rows:
                    if state["decoded_consumed"]!=prefix_bytes or prefix.hexdigest()!=prefix_sha:
                        raise ValueError("first_million_decoded_prefix_mismatch")
                    state["prefix_verified"]=True
                    if reached():state["stop"]="target_reached";break
            else:
                phase="unknown"
                try:
                    row=json.loads(line);f=row["fen"]
                    if not isinstance(f,str) or len(f.split())!=4:raise Rejected("not_fen4")
                    b=chess.Board(f+" 0 1");phase=phase_name(b)
                    if phase=="opening_like":raise Rejected("phase_priority_skip")
                    if prior.get(phase,0)+count[phase]>=quotas[phase]:raise Rejected("phase_quota_filled")
                    b,cp,m=select(row,*PROFILES["broad"])
                    why=profile_reason(b,cp,m,PROFILES["conservative"])
                    if why:raise Rejected(why)
                    s=strata(b);fen,k=add_candidate(db,b,s)
                    q.write(canon({"line":n,"decoded_byte_offset":offset,"raw_line_sha256":hashlib.sha256(line).hexdigest(),
                                   "source_snapshot_etag":ETAG,"verified_first_million_sha256":prefix_sha,
                                   "fen4":fen,"network_key":k.hex(),"original_cp_white":cp,
                                   "projected_cp_stm":cp if b.turn else -cp,"strata":s,"selection":m,
                                   "selection_kind":"conservative_continuation"})+"\n")
                    count[phase]+=1
                except Rejected as e:reject[str(e)]+=1
                except (ValueError,TypeError,KeyError,IndexError,AttributeError,UnicodeDecodeError):reject["malformed_or_illegal"]+=1
                rawphase[phase]+=1
                if reached():state["stop"]="target_reached";break
                if sum(count.values())>=new_cap:state["stop"]="candidate_cap";break
            if n>=rows_cap:state["stop"]="row_cap";break
            if n%10000==0:db.commit()
    except TimeoutError:state["stop"]="time_cap"
    finally:
        state.update(prefix_sha256_observed=prefix.hexdigest(),decoded_consumed_sha256=consumed.hexdigest(),
                     accepted_phase=dict(count),reject=dict(reject),raw_continuation_phase=dict(rawphase))
    db.commit()
    if not state["prefix_verified"]:state["stop"]="unverified_prefix_"+str(state["stop"])
    if sum(count.values())+sum(reject.values())!=max(0,state["rows"]-prefix_rows):
        raise ValueError("continuation_accounting")
    if sum(count.values())+sum(prior.values())!=db.execute("SELECT count(*) FROM network").fetchone()[0]:
        raise ValueError("network_accounting")
    return count
def run(a):
    import zstandard as zstd
    start=time.monotonic(); deadline=start+a.seconds-5
    if not (PREFIX_ROWS<=a.rows<=CAP_ROWS and 1<=a.compressed_mib<=512 and
            1<=a.decoded_mib<=3072 and 10<=a.seconds<=CAP_SECONDS and 1<=a.max_new<=CAP_NEW):
        raise ValueError("hard_limits")
    if bool(a.recovery)!=bool(a.recovery_report) or bool(a.recovery)!=bool(a.recovery_report_sha):raise ValueError("paired_recovery_inputs")
    out=P(a.output);out.mkdir(parents=True,exist_ok=False)
    state={};http={};reader=None
    db=init_db(out/"keys.sqlite")
    qpath=out/"quarantine.jsonl"
    try:
        prior,prior_receipt=load_prior(a,db,deadline)
        with qpath.open("w",encoding="utf-8") as q:
            resp,http=open_http(a.compressed_mib*MIB,deadline)
            with contextlib.closing(resp):
                reader=BoundedHTTP(resp,a.compressed_mib*MIB,deadline)
                with zstd.ZstdDecompressor().stream_reader(reader,read_across_frames=True,closefd=False) as stream:
                    result=scan(stream,db,q,prior,state,deadline,a.rows,a.decoded_mib*MIB,a.max_new)
        combined=prior+result
        report={"schema":"BT_EXT_PREMIUM_STREAM_V1","status":"QUARANTINE_NO_TRAINING",
                "source_url":SOURCE,"source_license":"CC0-1.0","source_version":MILLION_VERSION,
                "http":http,"received_compressed_bytes":reader.received,"received_compressed_sha256":reader.sha.hexdigest(),
                "state":state,"prior_gate":prior_receipt,"prior_phase":dict(prior),"combined_phase":dict(combined),
                "desired_balanced_quota_15_60_25":QUOTAS,"remaining_by_phase":{p:max(0,n-combined.get(p,0)) for p,n in QUOTAS.items()},
                "target_reached":state["stop"]=="target_reached" and state["prefix_verified"],
                "candidate_sha256":digest(qpath,start+a.seconds,512*MIB),"new_candidates":sum(result.values()),
                "normalization_verified":False,"global_holdout_verified":False,"history_known":False,"trainable_rows":0,
                "record_scope":"conservative continuation only, prior recovery separate if provided; no BTD export",
                "selection_profile":PROFILES["conservative"],"cluster_cap_combined":8,"elapsed_s":round(time.monotonic()-start,3)}
        (out/"report.json").write_text(canon(report)+"\n")
        return report
    except Exception as e:
        (out/"failure.json").write_text(canon({"status":"QUARANTINE_INCOMPLETE_ERROR","type":type(e).__name__,"reason":str(e),
            "http":http,"state":state,"received_compressed_bytes":None if reader is None else reader.received,
            "trainable_rows":0})+"\n")
        raise
    finally:db.close()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ("base","base-report","output"):p.add_argument("--"+x,required=True)
    for x in ("recovery","recovery-report","recovery-report-sha"):p.add_argument("--"+x)
    for x,d in (("rows",CAP_ROWS),("compressed-mib",512),("decoded-mib",3072),("seconds",CAP_SECONDS),("max-new",CAP_NEW)):
        p.add_argument("--"+x,type=int,default=d)
    print(canon(run(p.parse_args())))
if __name__=="__main__":main()
