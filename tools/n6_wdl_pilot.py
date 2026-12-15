#!/usr/bin/env python3
"""Bounded same-init, same-data N6 objective A/B. Dry-run unless explicitly authorized.

No change to an engine, existing run, or deployed network. A passing candidate
is eligible only for further chess tests; never automatically release it.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
TEACHER_SHA = "43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5"
HISTORICAL_PACK_SHA = "d98ff8ffc709a694f76441ad072941676abcbee8fa02f97d62c9fc0036c9b02f"
BATCH = 8192
MAX_TRAIN_ROWS = 1_000_000


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify_pack(path):
    pack = path.resolve()
    manifest = json.loads((pack / "manifest.json").read_text())
    if (manifest.get("format"), manifest.get("record_bytes")) != ("BTDATA1", 32):
        raise ValueError("unexpected data format")
    counts = {"train": 0, "validation": 0}
    seen = set()
    first_train = None
    for entry in manifest["files"]:
        name, split, rows = entry["file"], entry["split"], entry["rows"]
        if (Path(name).name != name or name in seen or split not in counts
                or type(rows) is not int or rows <= 0):
            raise ValueError("invalid or duplicate shard entry")
        seen.add(name)
        shard = (pack/name).resolve()
        if not shard.is_relative_to(pack) or shard.stat().st_size != rows*32 or digest(shard) != entry["sha256"]:
            raise ValueError(f"invalid shard: {name}")
        counts[split] += rows
        if split == "train" and first_train is None:
            first_train = rows
    if counts != manifest["rows"] or not all(counts.values()):
        raise ValueError("split count mismatch")
    if not BATCH <= first_train <= MAX_TRAIN_ROWS:
        raise ValueError("first training shard must contain 8192..1000000 rows; do not silently run a large job")
    return digest(pack/"manifest.json"), counts, first_train


def check_source(pack_sha, receipt, historical=False, qc_report=None):
    if historical:
        if pack_sha != HISTORICAL_PACK_SHA or receipt is not None or qc_report is not None:
            raise ValueError("historical diagnostic must use only the exact audited 25M pack, no human receipt")
        return {"source_kind":"historical_selfplay_diagnostic", "release_candidate_permitted":False}
    if pack_sha == HISTORICAL_PACK_SHA:
        raise ValueError("old 25M selfplay pack cannot be used as independent human data")
    if receipt is None or qc_report is None:
        raise ValueError("human-source QC receipt and original QC report required")
    r = json.loads(receipt.read_text())
    if (r.get("pack_manifest_sha256") != pack_sha or r.get("source_kind") != "independent_human_games"
            or any(r.get(k) is not True for k in ("game_split_verified", "holdout_exact_and_mirror_excluded",
                                                "source_game_independence_verified", "label_qc_passed"))
            or any(not isinstance(r.get(k), str) or not r[k].strip()
                   for k in ("source", "license", "reviewer", "qc_report_sha256"))
            or not re.fullmatch(r"[0-9a-f]{64}",r["qc_report_sha256"])
            or digest(qc_report)!=r["qc_report_sha256"]):
        raise ValueError("human QC receipt missing required review/provenance; do not manufacture one")
    return {"source_kind":r["source_kind"],"receipt_sha256":digest(receipt),"qc_report_sha256":digest(qc_report),
            "release_candidate_permitted":False,
            "scope":"Receipt attestation only; independently review QC/source evidence before execution."}


def plan(args):
    teacher, pack, engine, out = (x.resolve() for x in (args.teacher,args.pack,args.engine,args.out))
    if digest(teacher) != TEACHER_SHA:
        raise ValueError("must use exact audited C_R2 teacher")
    if not engine.is_file() or out.exists():
        raise ValueError("engine must exist and output directory must be new")
    if out.is_relative_to(pack):
        raise ValueError("output must be outside source pack")
    manifest, counts, rows = verify_pack(pack)
    batch=getattr(args,"batch",BATCH)
    epochs=getattr(args,"epochs",1);lr=getattr(args,"lr",1e-4)
    if not (1<=epochs<=40 and 1e-5<=lr<=2e-3):raise ValueError("epochs 1..40, lr 1e-5..2e-3")
    if batch not in (2048,4096,8192) or rows<batch:
        raise ValueError("pilot batch must be 2048, 4096 or 8192, with at least one full batch")
    source = check_source(manifest, args.human_receipt, args.historical_selfplay_diagnostic, args.human_qc_report)
    prefix = [sys.executable]
    init = out/"teacher-h512.pt"
    commands = {"host_tests":prefix+["-m","unittest","discover","-s",str(HERE.parent/"tests"),"-p","test_n6_teacher_guard*.py","-v"],
                "policy_tests":prefix+["-m","unittest","discover","-s",str(HERE.parent/"tests"),"-p","test_n6_wdl_policy.py","-v"],
                "init":prefix+[str(HERE/"n6_active_warmstart.py"),"--source",str(teacher),"--out",str(init),
                               "--hidden","512","--seed","6","--pair-weight","4"]}
    arms = []
    for name, lam in (("score-only", "0.0"), ("wdl-control", "0.25")):
        d=out/name
        train=prefix+[str(HERE/"nnue_train.py"),"--pack",str(pack),"--out",str(d),
             "--hidden","512","--arch","2","--bucket-scheme","1","--qat",
             "--init-checkpoint",str(init),"--teacher-bnn",str(teacher),"--freeze-teacher-hidden","256",
             "--teacher-anchor","0.25","--teacher-drift-cp","150","--teacher-max-drift-cp","500",
             "--save-best","--wdl-lambda",lam,"--seed","6","--epochs",str(epochs),"--train-shard-limit","1",
             "--batch",str(batch),"--lr",repr(lr),"--lr-final-ratio","0.1","--weight-decay","0",
             "--stream-chunk-rows","262144","--device","cuda","--owner-approved-gpu"]
        export=prefix+[str(HERE/"nnue_export.py"),"--run",str(d),"--pack",str(pack),"--teacher-bnn",str(teacher),
             "--checkpoint","best.pt","--out",str(out/(name+".bnn")),"--report",str(out/(name+"-q3.json")),
             "--engine",str(engine),"--fast-validation"]
        arms.append({"name":name,"lambda":float(lam),"train":train,"export":export})
    return {"schema":1,"teacher_sha256":TEACHER_SHA,"engine_sha256":digest(engine),
            "pack_manifest_sha256":manifest,"source":source,"rows":counts,
            "selected_first_shard_rows":rows,"batch":batch,"steps_per_arm":(rows//batch)*epochs,"epochs":epochs,"lr":lr,"release_approved":False,
            "commands":commands,"arms":arms}


def assert_equal_recipe(a,b,p):
    if {k:v for k,v in a.items() if k!="lambda"} != {k:v for k,v in b.items() if k!="lambda"}:
        raise RuntimeError("arm configs differ beyond lambda")
    for cfg, lam in ((a,0.0),(b,.25)):
        if (cfg["lambda"] != lam or cfg["pack_manifest_sha256"]!=p["pack_manifest_sha256"]
                or cfg["teacher_bnn_sha256"]!=p["teacher_sha256"]):
            raise RuntimeError("objective or provenance mismatch")


def run(args, p):
    if not (args.execute and args.owner_approved_gpu and args.exclusive_resources_confirmed):
        raise ValueError("explicit execution, GPU approval and exclusive resource handoff required")
    if args.historical_selfplay_diagnostic and not args.owner_approved_historical_selfplay:
        raise ValueError("historical selfplay diagnostic needs separate explicit owner approval")
    import torch  # compulsory host-side optimizer test must not be skipped
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable; do not silently fall back")
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    (out/"plan.json").write_text(json.dumps(p,indent=2)+"\n")
    for c in p["commands"].values():
        subprocess.run(c,check=True)
    results=[]
    for arm in p["arms"]:
        name=arm["name"]; d=out/name
        subprocess.run(arm["train"],check=True)
        cfg=json.loads((d/"config.json").read_text())
        guard_rows=[r for r in map(json.loads,(d/"metrics.jsonl").read_text().splitlines()) if "teacher_guard" in r]
        if len(guard_rows)!=p["epochs"] or guard_rows[-1]["step"]!=p["steps_per_arm"]:
            raise RuntimeError("unexpected final guard count/step; do not compare unequal budgets")
        state=torch.load(d/"checkpoint.pt",map_location="cpu",weights_only=True)
        if state["step"]!=p["steps_per_arm"] or state["config"]!=cfg:
            raise RuntimeError("final checkpoint step or config mismatch")
        del state
        if cfg["lambda"]!=arm["lambda"]:
            raise RuntimeError("incorrect actual WDL weight")
        if not (d/"best.pt").exists():
            disposition="guard_rejected"
        else:
            exp=subprocess.run(arm["export"])
            rp=out/(name+"-q3.json")
            if not rp.exists():
                raise RuntimeError("export failed without a guarded report")
            report=json.loads(rp.read_text())
            candidate=out/(name+".bnn")
            if exp.returncode==0 and report.get("guarded_export_pass") is True and candidate.is_file():
                if report["file_sha256"]!=digest(candidate):
                    raise RuntimeError("exported network hash mismatch")
                disposition="eligible_for_offline_chess_tests_only"
            elif exp.returncode!=0 and report.get("guarded_export_pass") is False and not candidate.exists():
                disposition="integer_guard_rejected"
            else:
                raise RuntimeError("inconsistent export disposition")
        results.append({"name":name,"lambda":arm["lambda"],"config":cfg,
                        "final_guard":guard_rows[-1]["teacher_guard"],"guard_history":[g["teacher_guard"]["candidate_loss"] for g in guard_rows],"disposition":disposition})
    assert_equal_recipe(results[0]["config"],results[1]["config"],p)
    (out/"comparison.json").write_text(json.dumps({"arms":results,"release_approved":False,
        "decision":"No automated strength/release decision. Compare common targets and independent chess tests."},indent=2)+"\n")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ("teacher","pack","engine","out"):
        parser.add_argument("--"+k,required=True,type=Path)
    parser.add_argument("--human-receipt",type=Path)
    parser.add_argument("--human-qc-report",type=Path)
    parser.add_argument("--batch",type=int,choices=(2048,4096,8192),default=BATCH,
                        help="predeclare smaller batches for small human packs; same in both arms")
    parser.add_argument("--epochs",type=int,default=1,help="predeclared, identical in both arms")
    parser.add_argument("--lr",type=float,default=1e-4,help="predeclared start LR, identical in both arms")
    parser.add_argument("--historical-selfplay-diagnostic",action="store_true")
    parser.add_argument("--owner-approved-historical-selfplay",action="store_true")
    parser.add_argument("--execute",action="store_true")
    parser.add_argument("--owner-approved-gpu",action="store_true")
    parser.add_argument("--exclusive-resources-confirmed",action="store_true")
    args=parser.parse_args()
    if args.execute and not (args.owner_approved_gpu and args.exclusive_resources_confirmed):
        parser.error("execution requires owner GPU approval and exclusive resource handoff")
    if args.execute and args.historical_selfplay_diagnostic and not args.owner_approved_historical_selfplay:
        parser.error("historical selfplay diagnostic requires explicit separate approval")
    p=plan(args)
    print(json.dumps(p,indent=2))
    if args.execute:
        run(args,p)


if __name__=="__main__":
    main()
