#!/usr/bin/env python3
"""AG05 E077 label-only candidate. Root review + new exclusive lease mandatory.
No source generation, training, pack export, transfer or historical gate release.
Uses exact own Gen13 history-aware deep teacher, 20k and 80k common row identity.
"""
import argparse,collections,csv,hashlib,io,json,os,re,subprocess,time
from pathlib import Path
import chess
from fresh_source_small import RUN,TRAIN,DEV,FULL_CAP,RESERVE,FLOOR,MARGIN,quality,canon,h,sha,readj,need,split
LABEL_RUN="AG05-E077-LABEL20-80-REVIEW"
CAP=32*1024**2
BATCH=64
PIN={"gen17-night/deep_teacher_history":"4f3dbc0f9477542e7bdfc7618add0c2811b59b4661f758ef5e39dc9c071dc30c",
     "gen17-night/deep_teacher_history.cpp":"13a05a8a66de699523c39cc671a3bfe3d2a92819ea3cf65ef5c31fcf9105410e",
     "gen17-recovery/gen13-c0.bnn":"134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96"}
ARMS=(20000,80000)
def source_manifest(source):
    need(source.is_dir()and not source.is_symlink(),"source path missing or symlink")
    files={}
    for p in sorted(source.iterdir()):
        need(p.is_file()and not p.is_symlink()and not p.name.startswith(".pending-"),"partial/foreign source artifact")
        files[p.name]={"sha256":sha(p),"bytes":p.stat().st_size}
    need({"CONTRACT.json","HOLDOUT.jsonl","JOBS.jsonl","FROZEN-SOURCE-ROWS.jsonl","SOURCE-REPORT.json"}<=files.keys(),"missing finalized source")
    return files
def budget(root,source_bytes=0,labels_bytes=0,next_bytes=0):
    s=os.statvfs(root);total=s.f_blocks*s.f_frsize;free=s.f_bavail*s.f_frsize
    floor=max(FLOOR,(total+9)//10)
    # Retain exact original entire-pilot cap less only already sealed stage bytes,
    # never reduce trainer/coordinator/floor/margin. Label cap independently 32MiB.
    need(0<=source_bytes<=16*1024**2 and 0<=labels_bytes<=CAP and 0<=next_bytes<=CAP-labels_bytes,"stage byte cap")
    remaining=max(FULL_CAP-source_bytes-labels_bytes,CAP-labels_bytes,next_bytes)
    required=floor+RESERVE+MARGIN+remaining
    return dict(total=total,free=free,floor=floor,reserve=RESERVE,margin=MARGIN,source_bytes=source_bytes,labels_bytes=labels_bytes,
        remaining_conservative_cap=remaining,required=required,ok=free>=required)
def write_new(out,name,value,source_bytes):
    blob=canon(value)+b"\n";used=sum(p.stat().st_size for p in out.iterdir()if p.is_file())
    need(budget(out,source_bytes,used,len(blob))["ok"],"disk hard stop")
    pending=out/(".pending-"+name);dest=out/name;need(not dest.exists()and not pending.exists(),"no overwrite")
    with pending.open("xb")as f:f.write(blob);f.flush();os.fsync(f.fileno())
    need(pending.read_bytes()==blob,"byte readback");os.link(pending,dest);pending.unlink()
    fd=os.open(out,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
def check_review(root,source,review_path,verify_path,lease):
    files=source_manifest(source); c=json.loads((source/"CONTRACT.json").read_text());r=json.loads((source/"SOURCE-REPORT.json").read_text())
    v=json.loads(verify_path.read_text());a=json.loads(review_path.read_text())
    need(c.get("run")==RUN and c.get("source_only") is True and c.get("historical_clearance") is False and c.get("training_authorized")is False,"source contract mismatch")
    need(r.get("run")==RUN and r.get("status")=="SOURCE_GATE_REVIEW_PENDING" and r.get("source_count_pass")is True and not r.get("failed_quotas"),"source quality gate BLOCK")
    need(r.get("counts")=={"train":TRAIN,"validation":DEV} and r.get("labels_authorized") is False and r.get("training_authorized")is False,"scope/count mismatch")
    need(v.get("independent_replay") is True and v.get("status")==r["status"] and v.get("rows")==TRAIN+DEV and v.get("counts")==r["counts"] and v.get("stats")==r["stats"] and v.get("failed_quotas")==[],"independent source verification BLOCK")
    need(v.get("source_rows_sha256")==files["FROZEN-SOURCE-ROWS.jsonl"]["sha256"]==r["source_rows_sha256"],"row receipt binding")
    need(r["contract_sha256"]==files["CONTRACT.json"]["sha256"],"source report contract binding")
    expected={"schema":"AG05_LABEL_REVIEW_V1","source_run":RUN,"label_run":LABEL_RUN,
        "source_manifest_sha256":h(canon(files)),"source_contract_sha256":files["CONTRACT.json"]["sha256"],
        "source_report_sha256":files["SOURCE-REPORT.json"]["sha256"],"independent_verify_sha256":sha(verify_path),
        "source_rows_sha256":files["FROZEN-SOURCE-ROWS.jsonl"]["sha256"],
        "fresh_only":True,"substantive_source_quality_review_pass":True,"known_exclusions_reviewed":True,
        "historical_unknowns_still_blocked":True,"label_only_authorized":True,"training_authorized":False,
        "coordinator_exclusive_lease":lease,"arms":[20000,80000]}
    need(isinstance(lease,str)and len(lease)>=8 and a==expected,"coordinator exact review/lease mismatch")
    for p,sh in PIN.items():need(sha(root/p)==sh,"teacher pin mismatch "+p)
    source_bytes=sum(x["bytes"]for x in files.values())
    need(budget(source,source_bytes)["ok"],"label storage BLOCK")
    return files,source_bytes,expected
def load_rows(source):
    rows=list(readj(source/"FROZEN-SOURCE-ROWS.jsonl"));need(len(rows)==TRAIN+DEV,"wrong frozen count")
    ids=set();keys=set();bygame=collections.defaultdict(list);rowhist={}
    for j,r in enumerate(rows):
        need(r["id"] not in ids and r["canonical_sha256"]not in keys and r["split"]==split(r["index"]),"duplicate or split mismatch")
        ids.add(r["id"]);keys.add(r["canonical_sha256"]);bygame[r["index"]].append((j,r))
    for f in sorted(source.glob("RAW-*.json")):
        rec=json.loads(f.read_text());blob=rec["stdout_utf8"].encode();need(h(blob)==rec["raw_stdout_sha256"],"raw sha mismatch")
        for raw in map(json.loads,blob.splitlines()):
            idx=raw["index"]
            if idx not in bygame:continue
            for j,r in bygame[idx]:
                need(j not in rowhist,"duplicate raw game identity")
                hist=raw["moves"][:r["ply"]];b=chess.Board()
                for u in hist:b.push_uci(u)
                gs=h(canon(raw));need(gs==r["game_sha256"] and h(canon(hist))==r["history_sha256"] and b.fen(en_passant="fen")==r["fen"],"raw history/state mismatch")
                need(h(canon([gs,r["ply"],r["canonical_sha256"]]))==r["id"] and not b.is_check() and not b.is_game_over()and not b.is_repetition(3),"row identity or illegal static")
                rowhist[j]=hist
    need(len(rowhist)==len(rows),"unresolved raw game/ply")
    return rows,rowhist
def parse_arm(blob,rows,ordinals,depth):
    z=list(csv.DictReader(io.StringIO(blob.decode("utf-8")),delimiter="\t"))
    need(len(z)==len(rows)and [int(x["position"])for x in z]==ordinals,"arm ID/order mismatch")
    out=[]
    for r,x,j in zip(rows,z,ordinals):
        actual=int(x["actual_nodes"]);d=int(x["depth"]);score=int(x["score"]);mv=chess.Move.from_uci(x["bestmove"])
        b=chess.Board(r["fen"]);need(0<actual<=depth and d>=1 and mv in b.legal_moves,"invalid actual budget/illegal bestmove")
        out.append(dict(id=r["id"],ordinal=j,nodes=actual,depth=d,cp=score,bestmove=mv.uci(),valid=actual==depth and d>=2 and abs(score)<31872))
    return out
def execute(root,source,out,review,verify,lease):
    files,source_bytes,approval=check_review(root,source,review,verify,lease)
    rows,hists=load_rows(source);need(source_manifest(source)==files,"source changed during replay")
    need(budget(out.parent,source_bytes)["ok"],"disk changed")
    out.mkdir(mode=0o700,parents=False,exist_ok=False)
    write_new(out,"LABEL-CONTRACT.json",dict(approval,teacher_pins=PIN,review_sha256=sha(review),source_training_authorized=False,
        exact_matched_rows=len(rows),same_input_both_arms=True,max_output_bytes=CAP),source_bytes)
    accepted=[];rejected=collections.Counter();nodes=collections.Counter();t=time.monotonic()
    for b in range(0,len(rows),BATCH):
        need(time.monotonic()-t<900,"wall hard stop")
        used=sum(p.stat().st_size for p in out.iterdir()if p.is_file())
        need(budget(out,source_bytes,used,2**20)["ok"],"disk before labels")
        subset=rows[b:b+BATCH];ords=list(range(b,b+len(subset)))
        inp="".join(str(j)+" "+" ".join(hists[j])+"\n"for j in ords).encode();arms={};raws={}
        for depth in ARMS:
            cmd=[str(root/"gen17-night/deep_teacher_history"),str(root/"gen17-recovery/gen13-c0.bnn"),str(depth)]
            p=subprocess.run(cmd,input=inp,capture_output=True,timeout=90,env={**os.environ,"OMP_NUM_THREADS":"1"})
            need(p.returncode==0 and len(p.stdout)<=2**20 and len(p.stderr)<=65536,"teacher process failure")
            z=parse_arm(p.stdout,subset,ords,depth)
            arms[depth]=z;nodes[depth]+=sum(x["nodes"]for x in z)
            raws[str(depth)]=dict(command=cmd,stdout_utf8=p.stdout.decode(),stdout_sha256=h(p.stdout),stderr_utf8=p.stderr.decode(),stderr_sha256=h(p.stderr),exit=p.returncode)
        paired=[]
        for r,a,z in zip(subset,arms[20000],arms[80000]):
            need(a["id"]==z["id"]==r["id"],"paired ID mismatch")
            if not(a["valid"]and z["valid"]):
                rejected[r["split"]]+=1;continue
            paired.append(dict(id=r["id"],source_ordinal=a["ordinal"],label20000=a["cp"],label80000=z["cp"],best20000=a["bestmove"],best80000=z["bestmove"],actual20000=a["nodes"],actual80000=z["nodes"],wdl=255))
            accepted.append(r)
        write_new(out,f"LABEL-BATCH-{b:06d}.json",dict(batch=b,input_sha256=h(inp),source_ids=[r["id"]for r in subset],arms=raws,paired=paired),source_bytes)
        need(sum(nodes.values())<=len(rows)*sum(ARMS),"total actual node cap")
    q=quality(accepted);status="PAIRED_TECHNICAL_REVIEW_PENDING"if not rejected and q["status"]=="SOURCE_GATE_REVIEW_PENDING"else"PAIRED_GATE_BLOCK"
    rep=dict(run=LABEL_RUN,status=status,actual_nodes=dict(nodes),matched_quality=q,rejected=dict(rejected),matched_rows=len(accepted),
        label_contract_sha256=sha(out/"LABEL-CONTRACT.json"),source_rows_sha256=files["FROZEN-SOURCE-ROWS.jsonl"]["sha256"],
        training_authorized=False,pack_exported=False,elapsed_s=time.monotonic()-t)
    write_new(out,"LABEL-REPORT.json",rep,source_bytes);print(json.dumps(rep,sort_keys=True),flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--source",type=Path,required=True)
    p.add_argument("--out",type=Path);p.add_argument("--review",type=Path);p.add_argument("--verify-receipt",type=Path);p.add_argument("--lease");p.add_argument("--execute",action="store_true");a=p.parse_args()
    root=a.root.resolve(strict=True);source=a.source.resolve(strict=True);need(source==root/"day25-expansion/agent05-fresh-source-small","source path isolation")
    if not a.execute:
        fs=source_manifest(source);print(json.dumps(dict(budget(source,sum(x["bytes"]for x in fs.values())),source_manifest_sha256=h(canon(fs)),files=fs,labels_authorized=False),sort_keys=True));return
    need(a.out and a.out.parent.resolve(strict=True)==root/"day25-expansion" and a.out.name=="agent05-fresh-label20-80" and a.review and a.verify_receipt and a.lease,"explicit label-only root/approval/lease required")
    execute(root,source,a.out,a.review,a.verify_receipt,a.lease)
if __name__=="__main__":main()
