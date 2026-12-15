#!/usr/bin/env python3
"""Full byte reconciliation of the paired packs against selection + raw label protocol (read-only). Aggregates only.
usage: n6_paired_pack_reconcile.py selection packs_dir labels_a,labels_b qc.json"""
import sys,json
from pathlib import Path
from collections import Counter
from n6_human_pack import load_selection,pack_fen,canonical_key,sha
def req(c,m):
    if not c:raise ValueError(m)
sel,packs,labs,qcj=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3].split(","),json.loads(Path(sys.argv[4]).read_text())
m,rows,games=load_selection(sel)
L=[json.loads(l) for f in labs for l in open(f)]
req([r["id"] for r in L]==[r["id"] for r in rows]==list(range(len(rows))),"label ids must cover selection exactly once, in order")
disp={n:Counter(r[str(n)]["why"] for r in L) for n in (40000,400000)}
req(disp[40000]["accepted"]==qcj["accepted_40k"] and disp[400000]["accepted"]==qcj["accepted_400k"],"qc accepted counts differ")
byid={r["id"]:r for r in rows};out={"selection_rows":len(rows),"dispositions":{str(k):dict(v) for k,v in disp.items()}}
exp_rows={"train":0,"validation":0};kept=[]
for lab,row in zip(L,rows):
    req(lab["id"]==row["id"] and lab["game_index"]==row["game_index"] and lab["split"]==row["split"] and lab["wdl"]==row["wdl"],f"label/selection identity row {row['id']}")
    for n in (40000,400000):
        s=lab[str(n)]
        if s["why"]=="accepted":req(type(s["score_cp"]) is int and -1000<=s["score_cp"]<=1000 and s["nodes"]>0 and s["depth"]>0,f"invalid label {row['id']} {n}")
    if lab["40000"]["why"]=="accepted" and lab["400000"]["why"]=="accepted":kept.append((lab,row));exp_rows[row["split"]]+=1
for n in (40000,400000):
    d=packs/f"pack{n//1000}k";man=json.loads((d/"manifest.json").read_text());seen=set();bytes_checked=0
    req(man["rows"]==exp_rows and man["teacher"]["nodes"]==n and man["release_approved"] is False,"manifest rows/nodes")
    req(sha(d/"labels.jsonl")==man["label_receipt_sha256"],"label receipt hash")
    lab_pack=[json.loads(l) for l in (d/"labels.jsonl").read_text().splitlines()]
    req(len(lab_pack)==len(kept),"pack labels count")
    files={e["split"]:e for e in man["files"]}
    handles={s:(d/files[s]["file"]).open("rb") for s in files}
    for s in files:
        req(sha(d/files[s]["file"])==files[s]["sha256"] and (d/files[s]["file"]).stat().st_size==32*files[s]["rows"]==32*exp_rows[s],f"shard {s}")
    for (lab,row),lp in zip(kept,lab_pack):
        req(lp["id"]==lab["id"] and lp["game_index"]==lab["game_index"] and lp["label"]=={k:v for k,v in lab[str(n)].items() if k!="why"},f"pack label record {lab['id']}")
        exp=pack_fen(row["fen"],lab[str(n)]["score_cp"],row["wdl"],row["game_index"])
        req(handles[row["split"]].read(32)==exp,f"byte mismatch row {row['id']} split {row['split']}")
        k=canonical_key(row["fen"]);req(k not in seen,"dup key");seen.add(k);bytes_checked+=32
    req(all(not h.read(1) for h in handles.values()),"trailing bytes")
    for h in handles.values():h.close()
    out[f"pack{n//1000}k"]={"records_checked":len(kept),"bytes_checked":bytes_checked,"manifest_sha256":sha(d/"manifest.json"),"label_receipt_sha256":man["label_receipt_sha256"],"result":"PASS"}
req(m["source_review"]["license"].startswith("CC0"),"license")
out["status"]="PASS_FULL_BYTE_RECONCILIATION";out["limitations"]=["selection replay vs source PGN performed by selection loader/recheck, not a second independent implementation","labels are same-teacher self-consistency, not independent truth","Lichess engine-assisted accounts cannot be excluded","raw label files hash-bound: see label_file_sha256"]
out["label_file_sha256"]={Path(f).name:sha(Path(f)) for f in labs}
print(json.dumps(out,indent=1))
