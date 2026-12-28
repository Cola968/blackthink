#!/usr/bin/env python3
"""Scale the original Lichess grouped JSONL *prefix* audit without admission or downloads."""
import argparse, collections, contextlib, hashlib, json, os, pathlib, sqlite3, time
import chess
from pilot import select, strata, pack, key, position, canon, sha, Rejected, SOURCE, PACKER_REF, PACKER_BLOB
P=pathlib.Path
MIB=1024**2
PROFILES={"broad":(18,50,800,60),"conservative":(22,100,600,35),"strict":(26,200,400,20)}
def band(x,edges):
    for e in edges:
        if x<e:return "<"+str(e)
    return ">="+str(edges[-1])
def profile_reason(b,cp,m,p):
    d,n,v,s=p
    if m["depth"]<d or m["knodes"]<n:return "shallow"
    if abs(cp)>v:return "extreme"
    if m["comparison_depth"]<d-4:return "no_distinct_depth"
    if abs(cp-m["comparison_cp"])>s:return "unstable"
    return None
def input_chunks(f,compressed,decoded_cap,state,start,seconds):
    """Emit complete newline-terminated rows and exact decoded byte offsets."""
    stream=f
    if compressed:
        import zstandard as zstd
        stream=zstd.ZstdDecompressor().stream_reader(f,read_across_frames=True,closefd=False)
    buf=b""; offset=0
    try:
        while state["decoded_bytes"]<decoded_cap:
            if time.monotonic()-start>=seconds:
                state["stop"]="time_cap";return
            raw=stream.read(min(65536,decoded_cap-state["decoded_bytes"]))
            if not raw:
                state["stop"]="source_prefix_eof";break
            state["decoded_bytes"]+=len(raw);buf+=raw
            while True:
                k=buf.find(b"\n")
                if k<0:break
                line=buf[:k+1];buf=buf[k+1:]
                if len(line)>MIB:raise ValueError("line cap exceeded")
                yield offset,line
                offset+=len(line)
            if len(buf)>MIB:raise ValueError("line cap exceeded")
        if state["stop"] is None:state["stop"]="decoded_cap"
        state["trailing_partial_bytes"]=len(buf)
    finally:
        if compressed:stream.close()
def strat_add(stats,b,cp,m,s):
    vals={"phase":s["phase"],"stm":"white" if b.turn else "black",
          "cp_sign":"positive" if cp>0 else "negative" if cp<0 else "zero",
          "abs_cp_band":band(abs(cp),(50,100,200,400,600)),
          "depth_band":band(m["depth"],(22,26,30,40)),
          "knodes_band":band(m["knodes"],(100,200,500,1000,5000)),
          "piece_count_band":band(len(b.piece_map()),(9,13,21,29)),
          "material_value_band":band(s["material_value"],(10,20,40,60)),
          "phase_units_band":band(s["phase_units"],(8,18,24))}
    for k,v in vals.items():stats[k][v]+=1
def run(a):
    t0=time.monotonic();src=P(a.input);out=P(a.output)
    if not 1<=a.rows<=100000 or not 1<=a.compressed_mib<=128 or not 1<=a.decoded_mib<=256 or not 1<=a.seconds<=300 or not 1<=a.cluster_cap<=100:raise ValueError("100k stage limits")
    size=src.stat().st_size
    if size>a.compressed_mib*MIB:raise ValueError("source byte cap")
    if sha(src)!=a.source_sha:raise ValueError("source prefix SHA mismatch")
    if out.exists():raise ValueError("refuse overwrite")
    if not a.source_version or not a.source_locator:raise ValueError("official snapshot identity required")
    out.mkdir(parents=True)
    state={"decoded_bytes":0,"trailing_partial_bytes":None,"stop":None}
    rawcount=accepted=0
    rejection=collections.Counter()
    profiles={p:collections.Counter() for p in PROFILES}
    before={n:collections.defaultdict(collections.Counter) for n in PROFILES}
    after=collections.defaultdict(collections.Counter)
    raw_strata=collections.defaultdict(collections.Counter); raw_meta=collections.Counter()
    db=sqlite3.connect(out/"keys.sqlite")
    db.execute("CREATE TABLE ident(fen TEXT PRIMARY KEY) WITHOUT ROWID")
    db.execute("CREATE TABLE network(k BLOB PRIMARY KEY) WITHOUT ROWID")
    db.execute("CREATE TABLE clusters(k TEXT PRIMARY KEY,n INTEGER NOT NULL) WITHOUT ROWID")
    db.execute("CREATE TABLE shapes(k TEXT PRIMARY KEY,n INTEGER NOT NULL) WITHOUT ROWID")
    db.execute("CREATE TABLE material(k TEXT PRIMARY KEY,n INTEGER NOT NULL) WITHOUT ROWID")
    inc=lambda table,x:db.execute(f"INSERT INTO {table} VALUES(?,1) ON CONFLICT(k) DO UPDATE SET n=n+1",(x,))
    def broad_reason(reason):
        for p in profiles:profiles[p][reason]+=1
        rejection[reason]+=1
    try:
        with open(src,"rb") as f,open(out/"quarantine.jsonl","w",encoding="utf-8") as q:
            chunks=input_chunks(f,a.compression=="zstd",a.decoded_mib*MIB,state,t0,a.seconds)
            with contextlib.closing(chunks):
                for offset,line in chunks:
                    if time.monotonic()-t0>=a.seconds:state["stop"]="time_cap";break
                    rawcount+=1
                    try:
                        row=json.loads(line)
                        # Descriptive baseline for selection bias (all valid FEN4,
                        # top original PV cp; not a legal PV/stability pass).
                        try:
                            raw_board=chess.Board(row["fen"]+" 0 1")
                            raw_top=max(row["evals"],key=lambda x:x["depth"])
                            raw_pv=raw_top["pvs"][0]
                            if len(row["fen"].split())!=4 or not raw_board.is_valid():raw_meta["invalid_fen4"]+=1
                            elif "mate" in raw_pv:raw_meta["mate"]+=1
                            elif type(raw_pv.get("cp")) is not int:raw_meta["missing_cp"]+=1
                            else:
                                strat_add(raw_strata,raw_board,raw_pv["cp"],raw_top,strata(raw_board));raw_meta["descriptive_cp_rows"]+=1
                        except (ValueError,TypeError,KeyError,IndexError,AttributeError):raw_meta["malformed"]+=1
                        b,cp,m=select(row,*PROFILES["broad"])
                        s=strata(b)
                        reasons={p:profile_reason(b,cp,m,v) for p,v in PROFILES.items()}
                        for p,why in reasons.items():
                            profiles[p][why or "accepted_raw"]+=1
                            if why is None:strat_add(before[p],b,cp,m,s)
                        why=reasons["conservative"]
                        if why:rejection[why]+=1
                        else:
                            fen=position(b);k=key(pack(b,0,0));cluster=canon([s["material"],s["pawn_structure"]])
                            seen_fen=db.execute("SELECT 1 FROM ident WHERE fen=?",(fen,)).fetchone()
                            seen_key=db.execute("SELECT 1 FROM network WHERE k=?",(k,)).fetchone()
                            c=db.execute("SELECT n FROM clusters WHERE k=?",(cluster,)).fetchone()
                            if seen_fen:rejection["exact_fen4_duplicate"]+=1
                            elif seen_key:rejection["network_duplicate"]+=1
                            elif c and c[0]>=a.cluster_cap:rejection["cluster_cap"]+=1
                            else:
                                db.execute("INSERT INTO ident VALUES(?)",(fen,));db.execute("INSERT INTO network VALUES(?)",(k,))
                                inc("clusters",cluster);inc("shapes",canon(s["pawn_structure"]));inc("material",canon(s["material"]))
                                strat_add(after,b,cp,m,s)
                                q.write(canon({"line":rawcount,"decoded_byte_offset":offset,"raw_line_sha256":hashlib.sha256(line).hexdigest(),"source_prefix_sha256":a.source_sha,"fen4":fen,"original_cp_white":cp,"projected_cp_stm":cp if b.turn else -cp,"network_key":k.hex(),"strata":s,"selection":m})+"\n")
                                accepted+=1
                    except Rejected as e:broad_reason(str(e))
                    except (ValueError,TypeError,KeyError,IndexError,AttributeError,UnicodeDecodeError):broad_reason("malformed_or_illegal")
                    if rawcount%10000==0:db.commit()
                    if rawcount>=a.rows:state["stop"]="row_cap";break
    except Exception as e:
        # Keep exceptional output in quarantine. Unexpected errors must fail loudly,
        # not report a complete cohort or unlock more resources.
        db.rollback();db.close()
        (out/"failure.json").write_text(canon({"status":"QUARANTINE_INCOMPLETE_ERROR","type":type(e).__name__,"raw_rows":rawcount,"decoded_bytes":state["decoded_bytes"]})+"\n")
        raise
    db.commit()
    assert accepted==db.execute("SELECT count(*) FROM ident").fetchone()[0]==db.execute("SELECT count(*) FROM network").fetchone()[0]
    shape_counts={table:{"distinct":db.execute(f"SELECT count(*) FROM {table}").fetchone()[0],"top_counts":db.execute(f"SELECT n FROM {table} ORDER BY n DESC LIMIT 10").fetchall()} for table in ("clusters","shapes","material")}
    db.close()
    report={"schema":"BT_EXT_SCALE_PREFIX_V1","status":"QUARANTINE_NO_TRAINING","source_url":SOURCE,"source_locator":a.source_locator,"source_version":a.source_version,"source_license":"CC0-1.0","source_prefix_sha256":a.source_sha,"source_prefix_file_bytes":size,"compression":a.compression,"decoded_bytes":state["decoded_bytes"],"stop":state["stop"],"trailing_partial_bytes":state["trailing_partial_bytes"],"raw_complete_rows":rawcount,"row_target":a.rows,"target_reached":rawcount==a.rows and state["stop"]=="row_cap","candidate_rows":accepted,"candidate_reject":dict(rejection),"raw_profile_sensitivity":{p:dict(v) for p,v in profiles.items()},"profile_parameters":PROFILES,"raw_top_cp_strata":raw_strata,"raw_top_metadata":raw_meta,"profile_raw_strata":before,"candidate_strata":after,"diversity":shape_counts,"candidate_sha256":sha(out/"quarantine.jsonl"),"packer_ref":PACKER_REF,"packer_blob":PACKER_BLOB,"cluster_cap":a.cluster_cap,"normalization_verified":False,"global_holdout_verified":False,"history_known":False,"representative_random_sample":False,"trainable_rows":0,"elapsed_s":round(time.monotonic()-t0,3)}
    assert accepted+sum(rejection.values())==rawcount
    for p in profiles:assert sum(profiles[p].values())==rawcount
    (out/"report.json").write_text(canon(report)+"\n")
    return report
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ("input","output","source-sha","source-version","source-locator"):p.add_argument("--"+x,required=True)
    p.add_argument("--compression",choices=("zstd","plain"),default="zstd")
    for x,d in (("rows",100000),("compressed-mib",128),("decoded-mib",256),("seconds",300),("cluster-cap",8)):p.add_argument("--"+x,type=int,default=d)
    a=p.parse_args();print(canon(run(a)))
if __name__=="__main__":main()
