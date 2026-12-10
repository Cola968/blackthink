#!/usr/bin/env python3
"""Read-only pre-training gate: validate pack and teacher provenance, histogram labels."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from nnue_pack import verify_pack

N4_SHA="f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1"
DTYPE=np.dtype([("placement","V24"),("cp","<i2"),("wdl","u1"),("stm","u1"),("game","<u4")])
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def audit(pack,teacher,network,max_zero_fraction,max_abs_cp):
    network_sha=digest(network)
    if network_sha!=N4_SHA:raise ValueError("wrong teacher network")
    verified=verify_pack(pack)
    m=json.loads((pack/"manifest.json").read_text())
    t=json.loads((teacher/"manifest.json").read_text())
    cfg=json.loads((teacher/"config.json").read_text())
    if (m["label_source"]!="teacher" or m["teacher_manifest_sha256"]!=digest(teacher/"manifest.json")
        or t["config_sha256"]!=digest(teacher/"config.json") or cfg.get("teacher_net_sha256")!=network_sha
        or m["source_manifest_sha256"]!=cfg["source_manifest_sha256"]):
        raise ValueError("teacher provenance mismatch")
    stats={}
    for split in ("train","validation"):
        histogram=np.zeros(65536,dtype=np.int64);wdl=np.zeros(4,dtype=np.int64)
        for e in m["files"]:
            if e["split"]!=split:continue
            with (pack/e["file"]).open("rb") as f:
                while len(a:=np.fromfile(f,dtype=DTYPE,count=262144)):
                    cp=a["cp"].astype(np.int32)
                    if np.any(np.abs(cp)>max_abs_cp):
                        raise ValueError("unexpected out-of-range cp; mate labels must be dropped by packer")
                    histogram+=np.bincount(cp+32768,minlength=65536)
                    wdl+=np.bincount(np.where(a["wdl"]==255,3,a["wdl"]),minlength=4)
        n=int(histogram.sum())
        if not n or int(wdl.sum())!=n:raise ValueError("empty split or WDL mismatch")
        if histogram[32768]/n>max_zero_fraction:raise ValueError("zero-score guard exceeded")
        stats[split]={"rows":n,"zero_fraction":float(histogram[32768]/n),"wdl_loss_draw_win_unknown":wdl.tolist(),
                      "draw_fraction_known":float(wdl[1]/max(1,sum(wdl[:3]))),
                      "cp_histogram":{str(i-32768):int(histogram[i]) for i in np.flatnonzero(histogram)}}
    if digest(pack/"manifest.json")!=verified["manifest_sha256"]:raise ValueError("pack changed")
    return {"status":"PASS","pack":verified,"teacher_net_sha256":network_sha,"teacher_manifest_sha256":digest(teacher/"manifest.json"),
            "max_zero_fraction":max_zero_fraction,"max_abs_cp":max_abs_cp,"files":m["files"],"splits":stats}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("pack","teacher","network","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--max-zero-fraction",type=float,default=.25)
    p.add_argument("--max-abs-cp",type=int,default=30000)
    a=p.parse_args()
    if not 0<a.max_zero_fraction<1 or not 0<a.max_abs_cp<=30000:p.error("invalid guard")
    report=audit(a.pack,a.teacher,a.network,a.max_zero_fraction,a.max_abs_cp)
    with a.out.open("x") as f:json.dump(report,f,indent=2);f.write("\n")
if __name__=="__main__":main()
