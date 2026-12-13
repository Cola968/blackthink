#!/usr/bin/env python3
"""Train one teacher-anchored candidate from verified mixed or broad pilot data.
Dry-run default, no matches or release; requires exclusive local CPU/GPU.
"""
import argparse,json,subprocess,sys,hashlib,time,os
from pathlib import Path
from n6_mix_packs import load_pack
from n6_active_warmstart import read_bnn,write_active

ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def validate(a):
    if getattr(a,"broad_pack",None):
        if not all((a.broad_campaign,a.exclude_keys,a.broad_manifest_sha,a.broad_campaign_sha,a.exclude_keys_sha)):
            raise ValueError("all broad source pins required")
        pack=a.broad_pack
        m,pin=load_pack(pack)
        if pin!=a.broad_manifest_sha.lower() or sha(a.broad_campaign)!=a.broad_campaign_sha.lower() or sha(a.exclude_keys)!=a.exclude_keys_sha.lower():
            raise ValueError("broad source pins mismatch")
        if m.get("source_campaign_sha256")!=a.broad_campaign_sha.lower() or m.get("excluded_keys_sha256")!=a.exclude_keys_sha.lower():
            raise ValueError("broad pack provenance mismatch")
        c=json.loads(a.broad_campaign.read_text(encoding="utf-8"))
        if c.get("schema")!="n6-scale100-v1" or not c.get("engine_sha256") or c.get("net_sha256")!=a.teacher_sha.lower():
            raise ValueError("broad teacher provenance mismatch")
        if m.get("status")!="quarantine-not-training-approved" or m.get("release_approved") is not False or not 4_250_000<=m["rows"]["train"]<=5_000_000 or m["rows"]["validation"]<=0:
            raise ValueError("not a completed broad-only pilot")
        if a.wdl!=0:
            raise ValueError("broad fallback is score-only")
    else:
        receipt=json.loads(a.ready.read_text(encoding="utf-8"))
        if receipt.get("status")!="data-ready" or receipt.get("release_approved") is not False:
            raise ValueError("not a completed quarantined DATA-READY receipt")
        pack=Path(receipt["mixed_pack"]).resolve()
        m,pin=load_pack(pack)
        if pin!=receipt["mixed_manifest_sha256"] or m["rows"]!=receipt["rows"] or m["rows"]["train"]!=5_000_000:
            raise ValueError("mixed pack/receipt mismatch")
        if m.get("train_source_rows")!={"broad":4_250_000,"targeted":750_000} or m.get("confirmed_same_teacher_configuration") is not True:
            raise ValueError("not the exact 85/15 pilot")
        if m.get("teacher_net_sha256")!=a.teacher_sha.lower():
            raise ValueError("mixed teacher hash mismatch")
    if sha(a.teacher)!=a.teacher_sha.lower() or sha(a.engine)!=a.engine_sha.lower():
        raise ValueError("engine or teacher hash mismatch")
    _,info,*_=read_bnn(a.teacher)
    _,arch,nf,old,scheme=info
    if arch!=2 or a.hidden<old or a.hidden not in (256,512,768,1024):
        raise ValueError("incompatible architecture/width")
    if not 3<=a.epochs<=4 or not 1e-6<=a.lr<=1e-4 or a.wdl not in (0.,.15):
        raise ValueError("bounded pilot training recipe")
    if a.wdl and not a.fresh_wdl_confirmed:
        raise ValueError("actual same-teacher fresh WDL required for nonzero result loss")
    if a.out.exists():raise FileExistsError("use a new run directory")
    return pack,scheme,pin

def commands(a,pack,scheme):
    init=a.out/"teacher-active-init.pt";run=a.out/"run"
    py=sys.executable
    train=[py,str(ROOT/"tools/nnue_train.py"),"--pack",str(pack),"--out",str(run),
           "--arch","2","--bucket-scheme",str(scheme),"--hidden",str(a.hidden),"--init-checkpoint",str(init),
           "--epochs",str(a.epochs),"--batch","8192","--lr",str(a.lr),"--lr-final-ratio","0.1",
           "--wdl-lambda",str(a.wdl),"--qat","--seed",str(a.seed),"--device","cuda","--owner-approved-gpu",
           "--threads","4","--stream-chunk-rows","262144","--checkpoint-every","100","--save-best"]
    if a.resident:train.append("--resident-chunk-shuffle")
    export=[py,str(ROOT/"tools/nnue_export.py"),"--run",str(run),"--pack",str(pack),"--checkpoint","best.pt",
            "--engine",str(a.engine),"--out",str(a.out/"candidate.bnn"),"--report",str(a.out/"q3.json")]
    return [train,export]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    source=p.add_mutually_exclusive_group(required=True)
    for k in ("ready","broad-pack"):source.add_argument("--"+k,type=lambda x:Path(x).resolve())
    for k in ("teacher","engine","out"):p.add_argument("--"+k,type=lambda x:Path(x).resolve(),required=True)
    for k in ("broad-campaign","exclude-keys"):p.add_argument("--"+k,type=lambda x:Path(x).resolve())
    for k in ("broad-manifest-sha","broad-campaign-sha","exclude-keys-sha"):p.add_argument("--"+k)
    for k in ("teacher-sha","engine-sha"):p.add_argument("--"+k,required=True)
    p.add_argument("--hidden",type=int,default=512);p.add_argument("--epochs",type=int,default=3);p.add_argument("--lr",type=float,default=3e-5)
    p.add_argument("--wdl",type=float,default=0.);p.add_argument("--seed",type=int,default=6)
    for k in ("fresh-wdl-confirmed","resident","execute","exclusive-cpu-confirmed","owner-approved-gpu"):p.add_argument("--"+k,action="store_true")
    a=p.parse_args()
    pack,scheme,pin=validate(a);plan=commands(a,pack,scheme)
    if not a.execute:print(json.dumps(dict(execute=False,pack_sha256=pin,commands=plan),indent=2));return
    if not(a.exclusive_cpu_confirmed and a.owner_approved_gpu):p.error("confirm actual exclusive CPU slot and authorized GPU use")
    import torch
    if not torch.cuda.is_available():raise RuntimeError("CUDA unavailable")
    a.out.mkdir(parents=True,exist_ok=False)
    source_pins=({str(a.ready):sha(a.ready)} if a.ready else
                 {str(a.broad_campaign):a.broad_campaign_sha.lower(),str(a.exclude_keys):a.exclude_keys_sha.lower()})
    state=dict(status="running",source="mixed-85-15" if a.ready else "broad-only-experiment",
               pack_sha256=pin,source_pins=source_pins,ready_sha256=sha(a.ready) if a.ready else None,teacher_sha256=a.teacher_sha,
               engine_sha256=a.engine_sha,commands=plan,release_approved=False)
    def save():
        # One writer; retry transient Windows reader locks, do not overwrite checkpoints.
        tmp=a.out/"status.tmp";tmp.write_text(json.dumps(state,indent=2),encoding="utf-8")
        for i in range(8):
            try:os.replace(tmp,a.out/"status.json");return
            except PermissionError:
                if i==7:raise
                time.sleep(.025*2**i)
    save()
    try:
        state["init"]=write_active(a.teacher,a.out/"teacher-active-init.pt",a.hidden,a.seed);save()
        for i,cmd in enumerate(plan):
            state["current_step"]=i;save();subprocess.run(cmd,cwd=ROOT,check=True)
        q=json.loads((a.out/"q3.json").read_text())
        ok=(q["q3_gates"]["Q3_FID_max_abs_cp_le_1.1"] is True and q["engine_cross_check"]["mismatches"]==0
            and q["engine_cross_check"]["positions"]>0 and q["file_sha256"]==sha(a.out/"candidate.bnn"))
        if not ok:raise ValueError("Q3 export fidelity failed")
        if sha(pack/"manifest.json")!=pin or sha(a.teacher)!=a.teacher_sha.lower() or sha(a.engine)!=a.engine_sha.lower():raise ValueError("input changed")
        if any(sha(Path(path))!=h for path,h in source_pins.items()):raise ValueError("source receipt changed")
        state.update(status="candidate-exported",candidate_sha256=sha(a.out/"candidate.bnn"),next_stage="paired quality and time acceptance")
        save()
    except BaseException as e:
        state.update(status="stopped",error=str(e));save();raise
    print(json.dumps(state,indent=2))
if __name__=="__main__":main()
