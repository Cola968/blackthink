#!/usr/bin/env python3
"""Sequential bounded controller for public CC0 quarantine candidate tranches.
No network code here; invokes the versioned source and candidate scripts only.
Never retries partial/failed tranches, changes existing files, or admits training.
"""
import argparse, datetime as dt, fcntl, hashlib, json, os, pathlib, re, shutil, signal, subprocess, sys, time
from overnight_candidates import (validate_manifest, BASE_PHASE, TARGET, PREMIUM_CANDIDATE_SHA, PREMIUM_REPORT_SHA,
                                  RECOVERY_REPORT_SHA, MILLION_VERSION, MILLION_SOURCE, ETAG, LM, ARCHIVE)
from quality_recovery import BASE_MILLION_CANDIDATE_SHA,BASE_MILLION_REPORT_SHA
P=pathlib.Path
GIB=1024**3
DISK_FLOOR=5*GIB
FRAME_SECONDS=600
SELECT_SECONDS=900
MAX_NEW_TRANCHES=3
FRAME_PINS={1:"1b1bd161f015e9d8179c1d799f5528af8a1fc2a5827bf9d5b24d591005aecd77",2:"490e20b508b5b704182c1690271c4a79e96ac3e865982ad393fdc5a5855b49e2"}
ACCEPTED_PINS={1:"cdcb5d28f2068acf6f8ffd2ad1907676a3375a95fee374fbded09e596edaf1ed"}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def now():return dt.datetime.now(dt.timezone.utc)
def date(s):
    d=dt.datetime.fromisoformat(s)
    require(d.tzinfo is not None,"deadline must have explicit UTC offset")
    return d.astimezone(dt.timezone.utc)
def sha(p,deadline=None,cap=512*1024**2):
    require(p.is_file() and p.stat().st_size<=cap,"file missing or cap: "+str(p))
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024**2),b""):
            if deadline is not None and time.monotonic()>=deadline:raise TimeoutError("preflight wall cap")
            h.update(b)
    return h.hexdigest()
def receipt(path,deadline=None):
    h=sha(path,deadline,4*1024**2)
    return json.loads(path.read_text(encoding="utf-8")),h
def choose_phase(phase):
    gap={p:max(0,TARGET[p]-phase.get(p,0)) for p in ("mid","end")}
    return max(gap,key=gap.get) if max(gap.values()) else None
def check_safe_dir(p,required):
    require(p.is_dir() and not p.is_symlink(),"missing/unsafe tranche dir: "+str(p))
    require(not any(x.name.endswith(".partial") or x.name=="failure.json" for x in p.iterdir()),"partial or failed tranche: "+str(p))
    for f in required:require((p/f).is_file() and not (p/f).is_symlink(),"incomplete tranche: "+str(p/f))
def failed_entries(root,path,pin,deadline):
    if not path and not pin:return {},None
    require(bool(path) and bool(pin),"paired failed ledger path/hash required")
    led,h=receipt(P(path),deadline)
    require(h==pin and led.get("schema")=="BT_EXT_FAILED_ATTEMPTS_V1" and isinstance(led.get("failed"),list)
            and led.get("source")==MILLION_SOURCE and led.get("etag")==ETAG and led.get("last_modified")==LM
            and led.get("archive_size")==ARCHIVE and led.get("prefix_excluded")==362414080,"failed ledger identity")
    result={}
    for e in led["failed"]:
        i=e.get("tranche")
        require(type(i) is int and 1<=i<=99 and i not in result and e.get("seed")==2026122900+i and
                type(e.get("exit")) is int and e["exit"]!=0 and e.get("admitted")==0 and bool(e.get("reason")),
                "failed tranche fields")
        f=root/f"frame_tranche{i:02d}";p=f/"candidates.jsonl.partial"
        require(f.is_dir() and not f.is_symlink() and p.is_file() and not p.is_symlink() and
                not (f/"receipt.json").exists() and not (f/"candidates.jsonl").exists() and
                not (root/f"accepted_tranche{i:02d}").exists(),"not an exclusively failed tranche")
        require(sha(p,deadline)==e.get("partial_sha256"),"failed tranche partial hash mismatch")
        spans=e.get("attempted_plan")
        require(isinstance(spans,list) and 1<=len(spans)<=12,"failed range plan missing")
        pairs=[]
        for w in spans:
            if isinstance(w,dict):start,end=w.get("start"),w.get("end")
            elif isinstance(w,list) and len(w)==2:start,end=w
            else:raise ValueError("failed range shape")
            require(type(start) is int and type(end) is int and 362414080<=start<=end<22553228074 and
                    1<=end-start+1<=12*1024**2,"failed range bounds")
            pairs.append((start,end))
        require(disjoint(pairs),"failed range overlap")
        result[i]={"entry":e,"ranges":pairs}
    require(disjoint([r for x in result.values() for r in x["ranges"]]),"cross failed range overlap")
    return result,h
def IDs(root,failed=None):
    failed=set(failed or {})
    frame=set();sel=set()
    for p in root.iterdir():
        if p.name.startswith("frame_tranche") or p.name.startswith("accepted_tranche"):
            m=re.fullmatch(r"(frame|accepted)_tranche(\d{2})",p.name)
            require(m is not None and p.is_dir() and not p.is_symlink(),"unexpected tranche path: "+p.name)
            n=int(m.group(2));require(1<=n<=99,"tranche index")
            (frame if m.group(1)=="frame" else sel).add(n)
    require(frame==set(range(1,max(frame,default=0)+1)) and failed.issubset(frame) and not failed.intersection(sel),
            "nonsequential tranche chain")
    frame_ok=frame-failed
    require(sel.issubset(frame_ok) and len(frame_ok)-len(sel)<=1 and
            (not frame_ok-sel or frame_ok-sel=={max(frame_ok)}),"nonsequential accepted chain")
    return frame_ok,sel
def base_paths(root,deadline):
    base=root/"phase2/audit1m";rec=root/"phase3/recovery1m";cont=root/"phase3/premium_stream"
    checks=((base/"report.json",BASE_MILLION_REPORT_SHA),(base/"quarantine.jsonl",BASE_MILLION_CANDIDATE_SHA),
            (rec/"report.json",RECOVERY_REPORT_SHA),(cont/"report.json",PREMIUM_REPORT_SHA),
            (cont/"quarantine.jsonl",PREMIUM_CANDIDATE_SHA))
    for p,h in checks:require(sha(p,deadline)==h,"exact base artifact digest mismatch: "+str(p))
    r,_=receipt(rec/"report.json",deadline)
    require(r.get("stage_complete") is True and r.get("trainable_rows")==0 and r.get("global_holdout_verified") is False
            and r.get("candidate_sha256")=="15e1691d9acbf7a9111c7e14223808b50b81ec5350d561f218433d20070a858a","recovery receipt")
    require(sha(rec/"quarantine.jsonl",deadline)==r["candidate_sha256"],"recovery candidates hash")
    return ["--base",str(base/"quarantine.jsonl"),"--base-report",str(base/"report.json"),
            "--recovery",str(rec/"quarantine.jsonl"),"--recovery-report",str(rec/"report.json"),
            "--recovery-report-sha",RECOVERY_REPORT_SHA,"--continuation",str(cont/"quarantine.jsonl"),
            "--continuation-report",str(cont/"report.json")]
def disjoint(ranges):
    s=sorted(ranges)
    return all(a<=b for a,b in s) and all(s[i][0]>s[i-1][1] for i in range(1,len(s)))
def frame_receipt(p,deadline,prior_hash,old_offsets,old_ranges,old_seeds):
    check_safe_dir(p,("receipt.json","candidates.jsonl"))
    f,h=receipt(p/"receipt.json",deadline);frames=validate_manifest(f)
    require((p/"candidates.jsonl").stat().st_size==f["candidate_bytes"] and sha(p/"candidates.jsonl",deadline)==f["candidate_sha256"],"frame candidates digest")
    require(f.get("prior_receipt_sha256")==prior_hash,"frame prior hash mismatch")
    seed=f.get("seed");require(type(seed) is int and 0<=seed<2**64 and seed not in old_seeds,"duplicate or invalid seed")
    require(f.get("used_seeds")==old_seeds+[seed],"seed ledger mismatch")
    require(f.get("prior_offset_count")==len(old_offsets) and not old_offsets.intersection(frames)
            and set(f["used_frame_offsets"])==old_offsets|set(frames),"frame offset ledger mismatch")
    ranges=[(w["start"],w["end"]) for w in f["windows"]]
    require(disjoint(old_ranges+ranges),"range overlap")
    # Earliest completed tranche may precede the range ledger field. Its exact
    # actual windows remain sufficient evidence; later ledger fields mandatory.
    used=f.get("used_range_spans")
    if used is not None:require(sorted(map(tuple,used))==sorted(old_ranges+ranges),"range ledger mismatch")
    else:require(prior_hash is None,"missing range ledger after first tranche")
    require(f.get("prior_range_count",len(old_ranges))==len(old_ranges),"prior range count mismatch")
    require(f.get("phase_target","mid-end") in ("mid","end","mid-end"),"source phase invalid")
    return f,h,old_offsets|set(frames),sorted(old_ranges+ranges),old_seeds+[seed]
def accepted_receipt(p,frame,frame_hash,prior_phase,chain,deadline):
    check_safe_dir(p,("report.json","quarantine.jsonl"))
    m,h=receipt(p/"report.json",deadline)
    require(m.get("schema")=="BT_EXT_OVERNIGHT_CANDIDATES_V1" and m.get("status")=="QUARANTINE_NO_TRAINING" and
            m.get("trainable_rows")==0 and m.get("global_holdout_verified") is False and m.get("normalization_verified") is False and
            m.get("source_version")==MILLION_VERSION and m.get("base_pool_sha256")==PREMIUM_CANDIDATE_SHA and
            m.get("prior_tranche_reports")==chain and m.get("prior_phase")==prior_phase and
            m.get("source_manifest_sha256")==frame_hash and m.get("source_candidate_sha256")==frame["candidate_sha256"] and
            m.get("source_available_rows")==frame["candidate_rows"],"accepted receipt manifest/base chain mismatch")
    require(m.get("stop") in ("input_complete","candidate_cap","target_reached"),"partial accepted selection; no retry")
    require(m.get("cluster_cap_combined")==8 and m["processed_rows"]+m["unprocessed_rows"]==frame["candidate_rows"]
            and m["new_candidates"]+sum(m["reject"].values())==m["processed_rows"],"accepted accounting")
    offsets={x["source_offset"] for w in frame["windows"] for x in w["frames"]}
    require(set(m["source_frame_offsets"])==offsets,"accepted frame offsets")
    add=m["accepted_phase"]
    require(all(p in ("mid","end") and type(v) is int and v>=0 for p,v in add.items()) and sum(add.values())==m["new_candidates"]
            and sum(m["accepted_kind"].values())==m["new_candidates"],"accepted phase/kind counts")
    combined={p:prior_phase[p]+add.get(p,0) for p in TARGET}
    require(m["combined_phase"]==combined and sha(p/"quarantine.jsonl",deadline)==m["candidate_sha256"],"accepted candidate digest or phase chain")
    require(m["remaining_by_phase"]=={p:max(0,TARGET[p]-combined[p]) for p in TARGET},"accepted target discrepancy")
    return m,h,combined
def inspect(root,deadline,failed=None,failed_hash=None):
    failed=failed or {}
    frame_ids,sel_ids=IDs(root,failed)
    offsets=set();ranges=[];seeds=[];last_frame=None;fh=None;phase=dict(BASE_PHASE);chain=[];previous=[];last=None
    for i in sorted(frame_ids):
        fp=root/f"frame_tranche{i:02d}"
        last_frame,fh,offsets,ranges,seeds=frame_receipt(fp,deadline,fh,offsets,ranges,seeds)
        require(last_frame["seed"]==2026122900+i,"tranche seed not exact")
        preceding={k:x for k,x in failed.items() if k<i}
        if preceding:
            require(last_frame.get("excluded_failed_seeds")==sorted(x["entry"]["seed"] for x in preceding.values()) and
                    sorted(map(tuple,last_frame.get("excluded_failed_spans",[])))==sorted(r for x in preceding.values() for r in x["ranges"]),
                    "frame failed avoidance receipt mismatch")
            require(last_frame.get("failed_ledger_sha256")==failed_hash,"frame failed ledger SHA mismatch")
        if i in FRAME_PINS:require(fh==FRAME_PINS[i],"historical frame receipt pin mismatch")
        if i in sel_ids:
            sp=root/f"accepted_tranche{i:02d}"
            last,h,phase=accepted_receipt(sp,last_frame,fh,phase,chain,deadline)
            if i in ACCEPTED_PINS:require(h==ACCEPTED_PINS[i],"historical accepted receipt pin mismatch")
            chain.append(h);previous.extend(["--previous",str(sp/"quarantine.jsonl"),str(sp/"report.json"),h])
    j=max(frame_ids,default=0)
    all_failed=[r for x in failed.values() for r in x["ranges"]]
    require(disjoint(ranges+all_failed),"successful frame overlaps failed plan")
    return {"last_frame_id":j,"last_accepted_id":max(sel_ids,default=0),"frame":last_frame,"frame_hash":fh,
            "last_attempted_id":max(set(frame_ids)|set(failed),default=0),"phase":phase,
            "used_seeds":seeds+[failed[i]["entry"]["seed"] for i in sorted(failed)],
            "previous_args":previous,"last_accepted":last}
def stage_plan(state):
    if state["last_frame_id"]!=state["last_accepted_id"]:return "select",state["last_frame_id"]
    if choose_phase(state["phase"]) is None:return "done",state["last_frame_id"]
    return "frame",state.get("last_attempted_id",state["last_frame_id"])+1
def sampler_flags(code_text,label_prefilter=None,failed_ledger=None,failed_hash=None):
    flags=[]
    if label_prefilter is not None:
        require(label_prefilter in ("none","necessary"),"invalid sampler label prefilter")
        require("--label-prefilter" in code_text,"sampler label-prefilter support missing")
        flags.extend(["--label-prefilter",label_prefilter])
    if failed_ledger is not None:
        require(bool(failed_hash) and "--failed-ledger-sha" in code_text,"sampler failed-ledger avoidance support missing")
        flags.extend(["--failed-ledger",str(P(failed_ledger).resolve()),"--failed-ledger-sha",failed_hash])
    return flags
def remaining_seconds(end,wall):
    return min((end-now()).total_seconds(),wall-time.monotonic())
def safe_disk(root):
    return shutil.disk_usage(root).free>=DISK_FLOOR
def execute(cmd,timeout,env):
    started=now();t=time.monotonic()
    p=subprocess.Popen(cmd,env=env,start_new_session=True)
    timedout=False
    try:rc=p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timedout=True
        os.killpg(p.pid,signal.SIGTERM)
        try:rc=p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid,signal.SIGKILL);rc=p.wait()
    return {"started_utc":started.isoformat(),"ended_utc":now().isoformat(),"seconds":round(time.monotonic()-t,3),
            "exit":rc,"timeout":timedout}
def run(a):
    end=date(a.deadline);t0=time.monotonic();wall=t0+a.wall_seconds
    require(a.confirmed_idle,"root must independently verify all existing frame/selector jobs terminal before acquiring batch")
    require(1<=a.max_tranches<=MAX_NEW_TRANCHES and 10<=a.wall_seconds<=6000 and
            1<=a.windows<=12 and 1<=a.max_candidates<=400000 and 1<=a.max_new<=100000 and
            1<=a.minimum_yield<=100000,"controller hard limits")
    root=P(a.work_root).resolve();o=root/"overnight"
    require(root.is_dir() and o.is_dir(),"existing work-root required")
    code=P(a.code_dir).resolve()
    for f in ("overnight_frames.py","overnight_candidates.py"):require((code/f).is_file(),"missing code "+f)
    output=P(a.receipt).resolve()
    require(output.is_relative_to(o) and output.parent.is_dir() and not output.exists(),"new batch receipt under overnight required")
    lock=(o/".batch.lock").open("a+")
    try:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError("another batch controller owns the lock")
        env=dict(os.environ)
        if a.pythonpath:env["PYTHONPATH"]=a.pythonpath
        results={"schema":"BT_EXT_OVERNIGHT_BATCH_V1","status":"QUARANTINE_NO_TRAINING","trainable_rows":0,
                 "deadline_utc":end.isoformat(),"start_utc":now().isoformat(),"wall_cap_seconds":a.wall_seconds,
                 "steps":[],"stop":"not_started","code_sha256":{f:sha(code/f,wall) for f in ("overnight_frames.py","overnight_candidates.py")}}
        def save():
            # Unique batch receipt; atomic replacement of this invocation's own file only.
            tmp=output.with_suffix(output.suffix+".tmp")
            tmp.write_text(json.dumps(results,sort_keys=True,indent=2)+"\n",encoding="utf-8")
            tmp.replace(output)
        with output.open("x",encoding="utf-8") as f:f.write(json.dumps(results)+"\n")
        count=0
        try:
            failed,failed_hash=failed_entries(o,a.failed_ledger,a.failed_ledger_sha,wall)
            results["failed_ledger_sha256"]=failed_hash;results["failed_tranche_ids"]=sorted(failed)
            require(safe_disk(root),"insufficient disk headroom")
            base=base_paths(root,wall)
            while count<a.max_tranches:
                if remaining_seconds(end,wall)<=0:results["stop"]="deadline_or_wall_cap";break
                if not safe_disk(root):results["stop"]="disk_floor";break
                state=inspect(o,wall,failed,failed_hash)
                job,i=stage_plan(state);results["combined_phase"]=state["phase"]
                if job=="done":results["stop"]="target_reached";break
                if job=="frame":
                    if i>99:results["stop"]="tranche_index_cap";break
                    if remaining_seconds(end,wall)<FRAME_SECONDS+SELECT_SECONDS+20:
                        results["stop"]="insufficient_full_tranche_time";break
                    phase=choose_phase(state["phase"]);seed=2026122900+i
                    require(seed not in state["used_seeds"],"planned seed already used")
                    fp=o/f"frame_tranche{i:02d}"
                    cmd=[sys.executable,str(code/"overnight_frames.py"),"--fetch-bounded-public-ranges","--seed",str(seed),
                         "--windows",str(a.windows),"--phase-target",phase,"--max-candidates",str(a.max_candidates),"--output-dir",str(fp)]
                    if state["last_frame_id"]:cmd.extend(["--resume-receipt",str(o/f"frame_tranche{state['last_frame_id']:02d}"/"receipt.json")])
                    cmd.extend(sampler_flags((code/"overnight_frames.py").read_text(encoding="utf-8"),
                                             a.label_prefilter,a.failed_ledger if failed else None,failed_hash))
                    r=execute(cmd,FRAME_SECONDS,env);r.update(stage="frame",tranche=i,phase=phase,seed=seed,label_prefilter=a.label_prefilter);results["steps"].append(r);save()
                    if r["exit"]!=0 or r["timeout"]:results["stop"]="frame_failed_no_retry";break
                    state=inspect(o,wall,failed,failed_hash)
                    require(stage_plan(state)==("select",i),"frame not complete")
                if not safe_disk(root):results["stop"]="disk_floor_before_selection";break
                if remaining_seconds(end,wall)<SELECT_SECONDS+10:results["stop"]="insufficient_selection_time";break
                fp=o/f"frame_tranche{i:02d}";ap=o/f"accepted_tranche{i:02d}"
                cmd=[sys.executable,str(code/"overnight_candidates.py"),*base,
                     "--source",str(fp/"candidates.jsonl"),"--source-report",str(fp/"receipt.json"),"--source-report-sha",state["frame_hash"],
                     "--output",str(ap),"--seconds","880","--max-new",str(a.max_new),*state["previous_args"]]
                r=execute(cmd,SELECT_SECONDS,env);r.update(stage="select",tranche=i);results["steps"].append(r);save()
                if r["exit"]!=0 or r["timeout"]:results["stop"]="selection_failed_no_retry";break
                state=inspect(o,wall,failed,failed_hash);last=state["last_accepted"];require(state["last_accepted_id"]==i,"selection not complete")
                count+=1;r["accepted_new"]=last["new_candidates"];r["candidate_sha256"]=last["candidate_sha256"]
                results["combined_phase"]=state["phase"];save()
                if choose_phase(state["phase"]) is None:results["stop"]="target_reached";break
                if last["new_candidates"]<a.minimum_yield:results["stop"]="insufficient_yield";break
            else:results["stop"]="invocation_tranche_cap"
        except Exception as e:
            results["stop"]="fail_closed";results["error"]=str(e);raise
        finally:
            results["completed_selection_tranches"]=count
            results["elapsed_seconds"]=round(time.monotonic()-t0,3);results["ended_utc"]=now().isoformat();save()
        return results
    finally:lock.close()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work-root",required=True);p.add_argument("--code-dir",default=str(P(__file__).resolve().parent))
    p.add_argument("--confirmed-idle",action="store_true",required=True,help="root verified no existing sampler/selector job active")
    p.add_argument("--failed-ledger");p.add_argument("--failed-ledger-sha")
    p.add_argument("--label-prefilter",choices=("none","necessary"),default=None,
                   help="explicit optional sampler label prefilter; omitted keeps sampler default")
    p.add_argument("--pythonpath");p.add_argument("--deadline",required=True);p.add_argument("--receipt",required=True)
    p.add_argument("--wall-seconds",type=int,default=5000);p.add_argument("--max-tranches",type=int,default=3)
    p.add_argument("--windows",type=int,default=4);p.add_argument("--max-candidates",type=int,default=400000)
    p.add_argument("--max-new",type=int,default=100000);p.add_argument("--minimum-yield",type=int,default=1000)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
if __name__=="__main__":main()
