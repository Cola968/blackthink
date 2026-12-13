#!/usr/bin/env python3
"""N6-A0: extract only raw teacher labels from existing N5 relabel campaign.
No new chess searches. Reads only selected original training rows; no N3
score, N3 validation labels or C/C_R2 calibrated scores are copied. WDL byte
is kept as historical outcome, not a deep-teacher label. Primary lambda=0.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import numpy as np


def sha(path):
    with Path(path).open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()


def require_hash(path,expected):
    actual=sha(path)
    if actual!=expected.lower(): raise ValueError(f"hash mismatch {path}: {actual}")
    return actual


def load_scores(files,n,index_field,score_field):
    scores=np.empty(n,dtype=np.int16); seen=np.zeros(n,dtype=np.bool_); provenance=[]
    for p in files:
        h=hashlib.sha256()
        with p.open("rb") as f:
            for lineno,line in enumerate(f,1):
                h.update(line)
                if not line.endswith(b"\n"): raise ValueError(f"truncated line {p}:{lineno}")
                x=json.loads(line)
                i=x[index_field]; s=x[score_field]
                if type(i)!=int or not 0<=i<n or seen[i]:
                    raise ValueError(f"duplicate/bad selection index {p}:{lineno}: {i}")
                if type(s)!=int or not -1000<=s<=1000:
                    raise ValueError(f"non-integer/out-of-range raw cp {p}:{lineno}: {s}")
                if x.get("mate") not in (None,False) or x.get("rejected",False):
                    raise ValueError(f"mate or rejected label {p}:{lineno}")
                scores[i]=s;seen[i]=True
        provenance.append({"file":str(p),"sha256":h.hexdigest()})
    if not seen.all(): raise ValueError(f"missing {np.count_nonzero(~seen)} labels")
    return scores,provenance


def select_records(pack,manifest,shards,rows):
    fs=[x for x in manifest["files"] if x["split"]=="train"]
    if not fs or np.any(shards<0) or np.any(shards>=len(fs)) or np.any(rows<0):
        raise ValueError("invalid original train coordinates")
    rec=np.empty((len(rows),32),dtype=np.uint8)
    for sh in np.unique(shards):
        spec=fs[int(sh)]; p=pack/spec["file"]
        if p.stat().st_size!=32*spec["rows"] or sha(p)!=spec["sha256"]:
            raise ValueError(f"corrupt source shard {p}")
        at=np.flatnonzero(shards==sh)
        if np.any(rows[at]>=spec["rows"]): raise ValueError(f"row outside source shard {p}")
        m=np.memmap(p,mode="r",dtype=np.uint8,shape=(spec["rows"],32))
        rec[at]=m[rows[at]]
    return rec


def identity(rec):
    return np.ascontiguousarray(np.concatenate((rec[:,:24],rec[:,27:28]),axis=1)).view("V25").ravel()


def game_validation(game,seed,percent):
    return int.from_bytes(hashlib.sha256(f"{seed}:n6-a0:{int(game)}".encode()).digest()[:8],"big")%100<percent


def run(a):
    if a.out.exists(): raise ValueError("refusing to overwrite output")
    if not 0<a.validation_percent<100 or a.expected_count<2: raise ValueError("bad split/count")
    manifesthash=require_hash(a.pack/"manifest.json",a.pack_sha)
    selectionhash=require_hash(a.selection,a.selection_sha)
    eng=require_hash(a.teacher_engine,a.engine_sha)
    net=require_hash(a.teacher_net,a.net_sha)
    # This verifies the supplied artifacts against their declared run hashes,
    # not that an arbitrary JSON score really came from those artifacts.
    m=json.loads((a.pack/"manifest.json").read_text())
    if m.get("format")!="BTDATA1" or m.get("record_bytes")!=32: raise ValueError("bad source format")
    with np.load(a.selection,allow_pickle=False) as sel:
        shard,row,cat=(sel[k] for k in ("shard","row","category"))
    n=a.expected_count
    if any(x.shape!=(n,) or x.dtype.kind not in "ui" for x in (shard,row,cat)): raise ValueError("bad selection shape/type")
    scores,labels=load_scores(a.labels,n,a.index_field,a.score_field)
    rec=select_records(a.pack,m,shard,row)
    if np.any(rec[:,26]>2) or np.any(rec[:,27]>1): raise ValueError("unknown historical result or side")
    keys=identity(rec)
    if len(np.unique(keys))!=n: raise ValueError("duplicate source network identities")
    # We never put these assessment positions in either train or validation.
    exclusive=set()
    for file in a.exclude_keys:
        for line in file.read_text().splitlines():
            if line.strip():
                k=bytes.fromhex(line.strip())
                if len(k)!=25: raise ValueError("bad exclusion key")
                exclusive.add(k)
    if not exclusive: raise ValueError("empty assessment exclusions")
    # Byte-for-byte preservation except the two signed little-endian score bytes.
    rec[:,24:26]=scores.astype("<i2").view(np.uint8).reshape(n,2)
    keep=~np.isin(keys,np.array(list(exclusive),dtype="V25"))
    rec=rec[keep];cat=cat[keep];scores=scores[keep]
    g=np.ascontiguousarray(rec[:,28:32]).view("<u4").ravel()
    uniq,inv=np.unique(g,return_inverse=True)
    bygame=np.array([game_validation(x,a.seed,a.validation_percent) for x in uniq])
    val=bygame[inv]
    if not val.any() or val.all(): raise ValueError("empty train/validation")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".n6-a0-",dir=a.out.parent) as temp:
        dest=Path(temp)/"pack";dest.mkdir()
        entries=[];stats={}
        for name,mask in (("train",~val),("validation",val)):
            file=dest/(name+"-000.btd")
            rec[mask].tofile(file)
            entries.append({"file":file.name,"split":name,"rows":int(mask.sum()),"sha256":sha(file)})
            k,c=np.unique(cat[mask],return_counts=True)
            stats[name]={"rows":int(mask.sum()),"games":int(len(np.unique(g[mask]))),
                         "categories":dict(zip(map(str,k),map(int,c))),
                         "mean_score_cp":float(scores[mask].mean()),"score_std_cp":float(scores[mask].std()),
                         "black_fraction":float(rec[mask,27].mean())}
        result={"schema":1,"format":"BTDATA1","record_bytes":32,"seed":a.seed,
                "status":"pure-teacher experimental, not externally accepted",
                "files":entries,"rows":{k:v["rows"] for k,v in stats.items()},"splits":stats,
                "input_rows":n,"excluded_assessment_rows":int(n-len(rec)),
                "source_pack_manifest_sha256":manifesthash,"selection_sha256":selectionhash,
                "teacher_engine_sha256":eng,"teacher_net_sha256":net,
                "teacher_score_field":a.score_field,"score_perspective":"side to move (operator-verified raw run)",
                "label_files":labels,"run_metadata_sha256":sha(a.run_metadata),
                "exclude_key_files":[{"file":str(p),"sha256":sha(p)} for p in a.exclude_keys],
                "validation_percent":a.validation_percent,"validation_split":"new game split from original TRAIN ONLY",
                "old_validation_used":False,"historical_wdl_byte_preserved":True,"recommended_wdl_lambda":0.0,
                "network_duplicate_keys":0,"train_validation_game_overlap":0,
                "note":"Game holdout only for this fine-tune; not necessarily unseen in parent network training."}
        (dest/"manifest.json").write_text(json.dumps(result,indent=2)+"\n")
        if a.out.exists(): raise ValueError("output exists")
        dest.rename(a.out)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ("pack","selection","teacher-engine","teacher-net","run-metadata","out"):
        p.add_argument("--"+x,type=Path,required=True)
    for x in ("pack-sha","selection-sha","engine-sha","net-sha","score-field"):
        p.add_argument("--"+x,required=True)
    p.add_argument("--labels",type=Path,nargs="+",required=True)
    p.add_argument("--exclude-keys",type=Path,nargs="+",required=True)
    p.add_argument("--index-field",default="selection_index")
    p.add_argument("--expected-count",type=int,default=2250000)
    p.add_argument("--validation-percent",type=int,default=10)
    p.add_argument("--seed",type=int,default=6)
    a=p.parse_args()
    print(json.dumps(run(a),indent=2))


if __name__=="__main__": main()
