#!/usr/bin/env python3
"""Independent byte reconciliation of the nested scale packs against selection + raw labels (read-only, aggregates only).
Re-derives the accepted-row lists itself. usage: n6_scale_reconcile.py selection packs_dir labels_a,labels_b qc.json out.json"""
import sys,json
from pathlib import Path
from collections import Counter
from n6_human_pack import load_selection,pack_fen,canonical_key,sha
def req(c,m):
    if not c:raise ValueError(m)
sel,packs,labs,outj=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3].split(","),Path(sys.argv[5])
m,rows,games=load_selection(sel);L=[json.loads(l) for f in labs for l in open(f)]
req([r["id"] for r in L]==list(range(len(L))),"label ids");rows=rows[:len(L)]
tr=[];va=[];disp=Counter();rel=0
for lab,row in zip(L,rows):
    req(lab["id"]==row["id"] and lab["game_index"]==row["game_index"] and lab["split"]==row["split"] and lab["wdl"]==row["wdl"],f"identity {row['id']}")
    a=lab["40000"];disp[a["why"]]+=1
    if a["why"]=="accepted":
        req(type(a["score_cp"]) is int and -1000<=a["score_cp"]<=1000 and a["nodes"]>0 and a["depth"]>0,"label 40k")
        exp_rel=a["tactical"] or abs(a["score_cp"])>=lab["rule_cp"]
        req(lab["relabel"]==exp_rel,f"relabel rule violated at {row['id']}")
    else:req(not lab["relabel"] and "400000" not in lab,"relabel on non-accepted")
    if lab["relabel"]:
        rel+=1;f=lab["400000"]
        if f["why"]=="accepted":req(-1000<=f["score_cp"]<=1000 and f["nodes"]>0,"label 400k")
    else:f=a
    if a["why"]=="accepted" and f["why"]=="accepted":
        (tr if row["split"]=="train" else va).append((row,f["score_cp"],lab))
res={"label_rows":len(L),"disp_40k":dict(disp),"relabeled":rel,"accepted_train":len(tr),"accepted_validation":len(va),"packs":{}}
vfile=None
for d in sorted(packs.iterdir()):
    if not (d/"manifest.json").exists():continue
    man=json.loads((d/"manifest.json").read_text());files={e["split"]:e for e in man["files"]}
    n=man["rows"]["train"];nv=man["rows"]["validation"]
    req(man["release_approved"] is False and n<=len(tr) and nv<=len(va),"manifest bounds")
    req(sha(d/"labels.jsonl")==man["label_receipt_sha256"],"label receipt hash")
    for sp,cnt in (("train",n),("validation",nv)):
        p=d/files[sp]["file"];req(sha(p)==files[sp]["sha256"] and p.stat().st_size==32*cnt==32*files[sp]["rows"],f"shard {sp}")
    src={"train":tr[:n],"validation":va[:nv]};seen=set();ok=0
    for sp in ("train","validation"):
        with (d/files[sp]["file"]).open("rb") as h:
            for row,cp,lab in src[sp]:
                req(h.read(32)==pack_fen(row["fen"],cp,row["wdl"],row["game_index"]),f"byte mismatch {d.name} {sp} row {row['id']}")
                k=canonical_key(row["fen"]);req(k not in seen,"dup key");seen.add(k);ok+=1
            req(not h.read(1),"trailing")
    vb=(d/files["validation"]["file"]).read_bytes()
    if vfile is None:vfile=vb
    req(vb==vfile,"validation file differs between packs")
    games_tr={r["game_index"] for r,_,_ in src["train"]};games_va={r["game_index"] for r,_,_ in src["validation"]}
    req(not games_tr&games_va,"game overlap train/validation")
    res["packs"][d.name]={"train":n,"validation":nv,"records_verified":ok,"train_games":len(games_tr),"val_games":len(games_va),"game_overlap":0,"cross_split_key_overlap":0}
res["status"]="PASS_FULL_BYTE_RECONCILIATION"
outj.write_text(json.dumps(res,indent=1));print(json.dumps(res,indent=1))
