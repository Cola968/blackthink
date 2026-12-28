"""Bounded deterministic dispersed CC0 Lichess frames; research only.

No arbitrary offsets, retries, source upload, training admission or BTD output.
This is a new bounded stage, not a reconstruction of missed prefix records.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import random
import signal
import struct
import time
import urllib.request

import dispersed_frames as d

PREFIX_EXCLUDED = 362_414_080
WINDOW_BYTES = 12 * 1024**2
MAX_WINDOWS = 12
MAX_TOTAL_RANGE = MAX_WINDOWS * WINDOW_BYTES
MAX_TOTAL_RAW = MAX_WINDOWS * d.MAX_DECODED
MAX_SECONDS = 600
MAX_CANDIDATES = 400_000
MAX_OUTPUT = 512 * 1024**2
STATUS = "RESEARCH_ONLY_NOT_TRAINING_ADMISSION"


def phase_selected(phase, target):
    d.require(target in ("mid", "end", "mid-end"), "invalid phase target")
    return phase in (("middle", "end") if target == "mid-end" else
                     ("middle",) if target == "mid" else ("end",))


def label_prefilter_reason(row, mode):
    """Only necessary metadata shared by both downstream selection hypotheses.

    Keep stable original order for tied depth, as pilot.select and
    quality_recovery.recover do. Not a sufficient quality/legality test.
    """
    d.require(mode in ("none","necessary"), "invalid label prefilter")
    if mode=="none":
        return None
    ranked=sorted(enumerate(row["evals"]),key=lambda x:-x[1]["depth"])
    _,e=ranked[0]
    if e["depth"]<22 or e["knodes"]<100:
        return "shallow"
    pv=e["pvs"][0]
    if "mate" in pv or type(pv.get("cp")) is not int:
        return "mate_or_missing_cp"
    if abs(pv["cp"])>600:
        return "extreme"
    if not any(18<=x["depth"]<e["depth"] for _,x in ranked[1:]):
        if e["depth"]<35 or e["knodes"]<5000:
            return "single_not_deep_enough"
    return None


def plans(seed, count, used_spans=()):
    d.require(type(seed) is int and 0 <= seed < 2**64, "invalid seed")
    d.require(type(count) is int and 1 <= count <= MAX_WINDOWS, "window count cap")
    rng = random.Random(seed)
    span = d.TOTAL - PREFIX_EXCLUDED
    used = sorted(used_spans)
    d.require(all(type(a) is int and type(b) is int and PREFIX_EXCLUDED <= a <= b < d.TOTAL
                  and b-a+1 <= WINDOW_BYTES for a,b in used), "invalid used range spans")
    out = []
    for i in range(count):
        low = PREFIX_EXCLUDED + span*i//count
        high = PREFIX_EXCLUDED + span*(i+1)//count
        d.require(high-low >= WINDOW_BYTES, "stratum too short")
        # Allowed start positions within each stratum, excluding any start
        # whose whole window would intersect a previously fetched span.
        choices = [(low, high-WINDOW_BYTES)]
        for a,b in used:
            forbidden_low,forbidden_high = a-WINDOW_BYTES+1,b
            new = []
            for x,y in choices:
                if y < forbidden_low or x > forbidden_high:
                    new.append((x,y))
                else:
                    if x < forbidden_low:
                        new.append((x,forbidden_low-1))
                    if y > forbidden_high:
                        new.append((forbidden_high+1,y))
            choices = new
        total = sum(y-x+1 for x,y in choices)
        if not total:
            continue # stratum exhausted: do not overlap an earlier range
        pick = rng.randrange(total)
        for x,y in choices:
            if pick <= y-x:
                start = x+pick
                break
            pick -= y-x+1
        out.append((start,start+WINDOW_BYTES-1))
    return out


def validate_range_response(status, headers, url, start, end):
    d.require(url == d.URL and status == 206, "response URL/status mismatch")
    d.require(0 <= start <= end < d.TOTAL and
              end-start+1 <= WINDOW_BYTES and start >= PREFIX_EXCLUDED, "range bounds")
    d.require(headers.get("ETag") == d.ETAG and headers.get("Last-Modified") == d.LAST_MODIFIED,
              "pinned snapshot mismatch")
    d.require(headers.get("Content-Range") == f"bytes {start}-{end}/{d.TOTAL}",
              "exact range mismatch")
    d.require(headers.get("Content-Length") == str(end-start+1), "range length mismatch")
    d.require(headers.get("Content-Encoding","identity") == "identity", "encoded range")


def fetch_window(start, end):
    n = end-start+1
    d.require(start >= PREFIX_EXCLUDED and end < d.TOTAL and 0 < n <= WINDOW_BYTES,
              "request outside bounds")
    request = urllib.request.Request(d.URL, headers={
        "Range": f"bytes={start}-{end}", "Accept-Encoding":"identity", "If-Range":d.ETAG})
    with urllib.request.build_opener(d.NoRedirect()).open(request, timeout=30) as r:
        validate_range_response(r.status,r.headers,r.geturl(),start,end)
        data = r.read(n+1)
    d.require(len(data)==n, "short/excess range")
    return data


def complete_frames(data):
    """Yield (offset, compressed bytes, next length); count incomplete headers.
    Candidate headers must have exact pzstd magic, 4-byte size field, and zstd
    magic immediately following. Complete candidates failing framing abort.
    """
    d.require(len(data)<=WINDOW_BYTES,"window cap")
    found=[]; incomplete=0; pos=0
    while True:
        off=data.find(d.SKIP_HEADER,pos)
        if off<0: break
        pos=off+1
        if off+16>len(data):
            incomplete+=1
            continue
        if data[off+12:off+16]!=d.ZSTD_MAGIC:
            continue
        size=struct.unpack_from("<I",data,off+8)[0]
        d.require(size>=6,"invalid candidate frame length")
        nxt=off+12+size
        if nxt+16>len(data):
            incomplete+=1
            continue
        d.require(data[nxt:nxt+8]==d.SKIP_HEADER and
                  data[nxt+12:nxt+16]==d.ZSTD_MAGIC, "complete candidate next header mismatch")
        next_size=struct.unpack_from("<I",data,nxt+8)[0]
        d.require(next_size>=6,"next frame length invalid")
        compressed=data[off+12:nxt]
        d.require(d.frame_size(compressed)==len(compressed),"compressed frame not consumed exactly")
        found.append((off,compressed,next_size))
        pos=nxt  # don't scan compressed payload for unrelated magic bytes
    return found,incomplete


def decode(compressed, remaining):
    import zstandard as zstd
    cap=min(d.MAX_DECODED,remaining)
    d.require(cap>0,"decoded budget exhausted")
    p=zstd.get_frame_parameters(compressed)
    d.require(p.has_checksum and p.dict_id==0 and p.window_size<=8*1024**2,
              "frame checksum/dictionary/window mismatch")
    d.require(p.content_size==zstd.CONTENTSIZE_UNKNOWN or 0<p.content_size<=cap,
              "declared decoded size exceeds remaining cap")
    try:
        # max_output_size limits unknown-content-size frames; the declared
        # content size was pre-checked above. Complete decompression verifies checksum.
        raw=zstd.ZstdDecompressor().decompress(compressed,max_output_size=cap)
    except zstd.ZstdError as exc:
        raise d.VerificationError("frame checksum/decode/cap failure") from exc
    d.require(0<len(raw)<=cap,"decoded cap")
    return raw


def interior_rows(raw):
    """First and last fragments dropped; interior rows retain exact byte offset."""
    file=io.BytesIO(raw)
    file.readline() # always drop first line; frame may begin mid-record
    index=0
    while True:
        byte_offset=file.tell()
        line=file.readline()
        if not line or not line.endswith(b"\n"):
            break
        payload=line[:-1]
        try:
            row=d.validate_row(json.loads(payload))
            raw_json=payload.decode("utf-8")
        except (ValueError,TypeError) as exc:
            raise d.VerificationError(f"invalid interior row {index} at byte {byte_offset}") from exc
        yield index,byte_offset,payload,raw_json,row
        index+=1


def envelope(index,byte_offset,payload,raw_json,row,offset,raw_hash,comp_hash,window_hash):
    return {"source_offset":offset,
            "interior_row_index":index, "decoded_row_offset":byte_offset,
            "row_sha256":d.sha(payload), "frame_raw_sha256":raw_hash,
            "frame_compressed_sha256":comp_hash, "window_sha256":window_hash,
            "phase":d.phase(row["fen"]), "raw_json":raw_json, "record":row}


class CandidateWriter:
    def __init__(self,file,max_count):
        self.file=file;self.max_count=max_count;self.count=0;self.size=0
        self.digest=hashlib.sha256();self.truncated=False

    def append(self,row):
        line=(json.dumps(row,separators=(",",":"),sort_keys=True,ensure_ascii=False)+"\n").encode("utf-8")
        if self.count>=self.max_count or self.size+len(line)>MAX_OUTPUT:
            self.truncated=True
            return False
        self.file.write(line)
        self.digest.update(line);self.count+=1;self.size+=len(line)
        return True


def load_prior(path,seed):
    if path is None:
        return set(),[],None,[]
    # Only a completed stage can supply a prior offset ledger.
    receipt_path=Path(path)
    d.require(receipt_path.stat().st_size<=4*1024**2,"prior manifest cap")
    with receipt_path.open("rb") as f:
        raw=f.read(4*1024**2+1)
    d.require(len(raw)<=4*1024**2,"prior manifest cap")
    obj=json.loads(raw)
    d.require(obj.get("status")==STATUS and obj.get("source")==d.URL and
              obj.get("etag")==d.ETAG and obj.get("last_modified")==d.LAST_MODIFIED and
              obj.get("archive_size")==d.TOTAL and obj.get("prefix_excluded")==PREFIX_EXCLUDED,
              "prior snapshot or status mismatch")
    seeds=obj.get("used_seeds"); offsets=obj.get("used_frame_offsets")
    d.require(isinstance(seeds,list) and all(type(x) is int and 0<=x<2**64 for x in seeds)
              and len(seeds)==len(set(seeds)) and seed not in seeds and obj.get("seed") in seeds,
              "prior seed ledger mismatch")
    d.require(isinstance(offsets,list) and
              all(type(x) is int and PREFIX_EXCLUDED<=x<d.TOTAL for x in offsets) and
              len(offsets)==len(set(offsets)), "prior offset ledger mismatch")
    # First-version receipts had windows but no cumulative range ledger.
    # In that case recover only ranges actually requested, never the unused plan.
    windows=obj.get("windows",[])
    d.require(isinstance(windows,list) and all(isinstance(w,dict) and
              type(w.get("start")) is int and type(w.get("end")) is int
              for w in windows), "prior windows malformed")
    actual=[(w["start"],w["end"]) for w in windows]
    spans=obj.get("used_range_spans",actual)
    d.require(isinstance(spans,list) and all(isinstance(p,(list,tuple)) and len(p)==2 and
              type(p[0]) is int and type(p[1]) is int and
              PREFIX_EXCLUDED<=p[0]<=p[1]<d.TOTAL and p[1]-p[0]+1<=WINDOW_BYTES
              for p in spans), "prior range ledger mismatch")
    used=sorted(tuple(p) for p in spans)
    d.require(len(used)==len(set(used)) and
              all(used[i][1]<used[i+1][0] for i in range(len(used)-1))
              and all(p in used for p in actual), "prior range ledger overlap or omissions")
    return set(offsets),seeds,d.sha(raw),used


def run(args):
    import zstandard # fail before any request if unavailable
    d.require(d.ctypes.util.find_library("zstd") is not None, "libzstd unavailable")
    d.require(type(args.max_candidates) is int and 1<=args.max_candidates<=MAX_CANDIDATES,
              "candidate count cap")
    phase_selected("middle",args.phase_target) # validate before I/O
    d.require(args.label_prefilter in ("none","necessary"), "invalid label prefilter")
    seen,previous_seeds,prior_hash,prior_ranges=load_prior(args.resume_receipt,args.seed)
    plan=plans(args.seed,args.windows,prior_ranges)
    d.require(bool(plan), "all requested strata exhausted")
    previous_count=len(seen)
    d.require(not args.output_dir.exists(),"output directory exists")
    args.output_dir.mkdir(parents=False,exist_ok=False)
    partial=args.output_dir/"candidates.jsonl.partial"
    started=time.monotonic()
    receipt={"status":STATUS,"source":d.URL,"etag":d.ETAG,"last_modified":d.LAST_MODIFIED,
             "archive_size":d.TOTAL,"prefix_excluded":PREFIX_EXCLUDED,"seed":args.seed,
             "used_seeds":previous_seeds+[args.seed],"prior_receipt_sha256":prior_hash,
             "prior_offset_count":previous_count,"prior_range_count":len(prior_ranges),
             "phase_target":args.phase_target,"label_prefilter":args.label_prefilter,
             "prefilter_rejections":{},"prefilter_retained":0,
             "eligible_raw_counts":{"opening_like":0,"middle":0,"end":0},
             "written_counts":{"middle":0,"end":0},
             "planned_window_count":len(plan),"requested_window_count":args.windows,"plan":[{"start":a,"end":b} for a,b in plan],
             "windows":[],"range_bytes":0,"decoded_bytes":0,
             "protected_exclusions_clear":False,"legal_moves_verified":False,
             "phase_proxy":"N/B=1,R=2,Q=4 both colors; middle>=8,<18, end<8",
             "max_candidates":args.max_candidates,"max_output_bytes":MAX_OUTPUT,
             "limits":{"windows":MAX_WINDOWS,"range_bytes":MAX_TOTAL_RANGE,
                       "decoded_bytes":MAX_TOTAL_RAW,"seconds":MAX_SECONDS},
             "termination":"plan_complete"}
    def deadline(*unused):
        raise d.VerificationError("600-second hard deadline")
    previous_handler=signal.signal(signal.SIGALRM,deadline)
    signal.setitimer(signal.ITIMER_REAL,MAX_SECONDS)
    try:
        with partial.open("xb") as file:
            writer=CandidateWriter(file,args.max_candidates)
            for start,end in plan:
                d.require(receipt["range_bytes"]+end-start+1<=MAX_TOTAL_RANGE,"aggregate download cap")
                data=fetch_window(start,end)
                receipt["range_bytes"]+=len(data)
                h=d.sha(data)
                frames,incomplete=complete_frames(data)
                w={"start":start,"end":end,"range_bytes":len(data),"sha256":h,
                   "frames":[],"incomplete_headers":incomplete,"duplicate_offsets":0}
                receipt["windows"].append(w)
                window_raw=0
                for off,compressed,next_size in frames:
                    abs_offset=start+off
                    if abs_offset in seen:
                        w["duplicate_offsets"]+=1
                        continue
                    remaining=min(d.MAX_DECODED-window_raw,MAX_TOTAL_RAW-receipt["decoded_bytes"])
                    if remaining<=0:
                        w["decoded_budget_skipped"]=True
                        break
                    raw=decode(compressed,remaining)
                    window_raw+=len(raw);receipt["decoded_bytes"]+=len(raw)
                    raw_hash=d.sha(raw);comp_hash=d.sha(compressed)
                    f={"source_offset":abs_offset,"compressed_bytes":len(compressed),
                       "decoded_bytes":len(raw),"frame_compressed_sha256":comp_hash,
                       "frame_raw_sha256":raw_hash,"next_frame_compressed_bytes":next_size,
                       "interior_rows":0,"candidate_rows":0,"eligible_phase_rows":0,
                       "eligible_raw_counts":{"opening_like":0,"middle":0,"end":0},
                       "prefilter_rejections":{},"prefilter_retained":0,
                       "written_counts":{"middle":0,"end":0}}
                    for i,b,p,j,row in interior_rows(raw):
                        f["interior_rows"]+=1
                        ph=d.phase(row["fen"])
                        f["eligible_raw_counts"][ph]+=1
                        receipt["eligible_raw_counts"][ph]+=1
                        if phase_selected(ph,args.phase_target):
                            f["eligible_phase_rows"]+=1
                            why=label_prefilter_reason(row,args.label_prefilter)
                            if why is not None:
                                for counts in (f["prefilter_rejections"],receipt["prefilter_rejections"]):
                                    counts[why]=counts.get(why,0)+1
                                continue
                            f["prefilter_retained"]+=1
                            receipt["prefilter_retained"]+=1
                            if not writer.truncated and writer.append(envelope(i,b,p,j,row,abs_offset,raw_hash,comp_hash,h)):
                                f["candidate_rows"]+=1
                                f["written_counts"][ph]+=1
                                receipt["written_counts"][ph]+=1
                    seen.add(abs_offset);w["frames"].append(f)
                    del raw
                    if writer.truncated or writer.count>=writer.max_count:
                        receipt["termination"]="candidate_output_cap"
                        break
                del data,frames
                if receipt["termination"]=="candidate_output_cap":
                    break
            receipt["candidate_rows"]=writer.count
            receipt["candidate_bytes"]=writer.size
            receipt["candidate_sha256"]=writer.digest.hexdigest()
            receipt["candidate_truncated"]=writer.truncated
        d.require(any(w["frames"] for w in receipt["windows"]),"no new verified complete frame")
        receipt["used_frame_offsets"]=sorted(seen)
        receipt["used_range_spans"]=sorted(prior_ranges+[(w["start"],w["end"]) for w in receipt["windows"]])
        receipt["duration_seconds"]=time.monotonic()-started
        d.require(receipt["duration_seconds"]<=MAX_SECONDS and receipt["decoded_bytes"]<=MAX_TOTAL_RAW,
                  "time/decoded aggregate cap")
        # No completed receipt if any frame validation or fetch failed.
        partial.rename(args.output_dir/"candidates.jsonl")
        with (args.output_dir/"receipt.json").open("x",encoding="utf-8") as file:
            json.dump(receipt,file,indent=2);file.write("\n")
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,previous_handler)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-bounded-public-ranges",action="store_true",required=True)
    parser.add_argument("--seed",type=int,required=True,help="unique deterministic stage seed")
    parser.add_argument("--windows",type=int,default=12)
    parser.add_argument("--phase-target",choices=("mid","end","mid-end"),default="mid-end")
    parser.add_argument("--label-prefilter",choices=("none","necessary"),default="none",
                        help="necessary label metadata only; downstream selector still required")
    parser.add_argument("--max-candidates",type=int,default=250_000)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--resume-receipt",type=Path,help="prior successful stage receipt (new seed required)")
    args=parser.parse_args()
    run(args)

if __name__=="__main__":
    main()
