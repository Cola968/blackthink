#!/usr/bin/env python3
"""Build two BTDATA1 packs from paired labels: identical positions/order/splits, only the label (40k vs 400k) differs.
Rows kept = accepted at BOTH budgets (no mate, |cp|<=1000, exact score). Tactical best moves kept.
usage: n6_label_pack.py selection labels_a.jsonl[,labels_b.jsonl] qc.json out_dir"""
import sys,json
from pathlib import Path
from n6_human_pack import load_selection,pack_fen,canonical_key,sha,PARAMS,ENGINE_SHA,write_json
from n6_wdl_pilot import TEACHER_SHA
sel,labs,qcjson,out=Path(sys.argv[1]),sys.argv[2].split(","),Path(sys.argv[3]),Path(sys.argv[4])
m,rows,games=load_selection(sel);byid={r["id"]:r for r in rows}
L=sorted((json.loads(l) for f in labs for l in open(f)),key=lambda r:r["id"])
assert [r["id"] for r in L]==sorted({r["id"] for r in L}),"duplicate ids"
keep=[r for r in L if r["40000"]["why"]=="accepted" and r["400000"]["why"]=="accepted"]
out.mkdir(parents=True,exist_ok=False)
qc=json.loads(qcjson.read_text())
for nodes in (40000,400000):
    d=out/f"pack{nodes//1000}k";d.mkdir();seen=set();cnt={"train":0,"validation":0}
    with (d/"train-00000.btd").open("xb") as tr,(d/"validation-00000.btd").open("xb") as va:
        S={"train":tr,"validation":va}
        for r in keep:
            row=byid[r["id"]];k=canonical_key(row["fen"])
            if k in seen:raise ValueError("duplicate key")
            seen.add(k);S[row["split"]].write(pack_fen(row["fen"],r[str(nodes)]["score_cp"],row["wdl"],row["game_index"]));cnt[row["split"]]+=1
    files=[{"file":f"{s}-00000.btd","split":s,"rows":cnt[s],"sha256":sha(d/f"{s}-00000.btd")} for s in ("train","validation")]
    lab=d/"labels.jsonl";lab.write_text("".join(json.dumps({"id":r["id"],"game_index":r["game_index"],"label":{k2:v for k2,v in r[str(nodes)].items() if k2!="why"},"disposition":"accepted"},sort_keys=True,separators=(",",":"))+"\n" for r in keep))
    cfg={"engine_sha256":ENGINE_SHA,"net_sha256":TEACHER_SHA,"hash_mb":16,"threads":1,"search_params":PARAMS,"nodes":nodes,"qc_nodes":1000000,
         "source_manifest_sha256":sha(sel/"manifest.json")}
    man={"schema":1,"format":"BTDATA1","record_bytes":32,"rows":cnt,"files":files,"source_kind":"independent_human_games",
         "source_selection_sha256":cfg["source_manifest_sha256"],"teacher":cfg,"label_receipt_sha256":sha(lab),
         "paired_label_budgets":[40000,400000],"status":"quarantine-awaiting-human-qc","release_approved":False}
    write_json(d/"manifest.json",man)
    write_json(d/"qc.json",{"pack_manifest_sha256":sha(d/"manifest.json"),"config":cfg,"rows":cnt,"paired_label_qc":qc,
        "selection_exclusion_sha256":m["exclusion_sha256"],"excluded_game_hashes_sha256":m["excluded_game_hashes_sha256"],
        "label_qc_passed":False,"scope":"Teacher self-consistency vs 1M-node teacher and Stockfish control sample; not independent truth or release approval."})
    src=m["source_review"]
    write_json(d/"human-review-template.json",{"pack_manifest_sha256":sha(d/"manifest.json"),"source_kind":"independent_human_games",
        "source":src["source"],"license":src["license"],"reviewer":"","qc_report_sha256":sha(d/"qc.json"),"game_split_verified":False,
        "source_game_independence_verified":False,"holdout_exact_and_mirror_excluded":False,"label_qc_passed":False})
    print(nodes,cnt,sha(d/"manifest.json"))
