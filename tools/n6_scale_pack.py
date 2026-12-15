#!/usr/bin/env python3
"""Build nested BTDATA1 packs (learning curve) from progressive labels.
Final label = 400k score if relabeled else 40k score; row kept iff that label is accepted (no mate, |cp|<=1000, exact score).
Train subsets are game-level prefixes of the selection order (nested); ONE common validation file (first VAL_ROWS accepted
validation-split rows) is shared byte-identically by all packs.
usage: n6_scale_pack.py selection labels_a,labels_b,... qc.json out_dir sizes(comma, 'all' allowed) [val_rows]"""
import sys,json
from pathlib import Path
from n6_human_pack import load_selection,pack_fen,canonical_key,sha,PARAMS,ENGINE_SHA,write_json
from n6_wdl_pilot import TEACHER_SHA
def final(r):return r["400000"] if r["relabel"] else r["40000"]
def accepted_rows(L,rows):
    out=[]
    for lab,row in zip(L,rows):
        f=final(lab)
        if lab["40000"]["why"]=="accepted" and f["why"]=="accepted":out.append((lab,row,f))
    return out
def main():
    sel,labs,qcj,out,sizes=Path(sys.argv[1]),sys.argv[2].split(","),Path(sys.argv[3]),Path(sys.argv[4]),sys.argv[5].split(",")
    val_rows=int(sys.argv[6]) if len(sys.argv)>6 else 20000
    m,rows,games=load_selection(sel)
    L=[json.loads(l) for f in labs for l in open(f)]
    if [r["id"] for r in L]!=list(range(len(L))) or L and len(L)>len(rows):raise SystemExit("label ids must be 0..N-1 in order")
    rows=rows[:len(L)]
    acc=accepted_rows(L,rows)
    val=[x for x in acc if x[1]["split"]=="validation"][:val_rows];tr=[x for x in acc if x[1]["split"]=="train"]
    qc=json.loads(qcj.read_text());out.mkdir(parents=True,exist_ok=False)
    vk={canonical_key(x[1]["fen"]) for x in val}
    for s in sizes:
        n=len(tr) if s=="all" else int(s);sub=tr[:n];name="pall" if s=="all" else f"p{int(s)//1000}k"
        d=out/name;d.mkdir();seen=set(vk)
        for lab,row,f in sub:
            k=canonical_key(row["fen"])
            if k in seen:raise ValueError("duplicate key across train/val")
            seen.add(k)
        with (d/"train-00000.btd").open("xb") as t:
            for lab,row,f in sub:t.write(pack_fen(row["fen"],f["score_cp"],row["wdl"],row["game_index"]))
        with (d/"validation-00000.btd").open("xb") as v:
            for lab,row,f in val:v.write(pack_fen(row["fen"],f["score_cp"],row["wdl"],row["game_index"]))
        cnt={"train":len(sub),"validation":len(val)}
        files=[{"file":f"{sp}-00000.btd","split":sp,"rows":cnt[sp],"sha256":sha(d/f"{sp}-00000.btd")} for sp in ("train","validation")]
        lab_f=d/"labels.jsonl";recs=[(x,"train") for x in sub]+[(x,"validation") for x in val]
        lab_f.write_text("".join(json.dumps({"id":lab["id"],"game_index":lab["game_index"],"relabel":lab["relabel"],"label":{k:v for k,v in f.items() if k!="why"},"disposition":"accepted","split":sp},sort_keys=True,separators=(",",":"))+"\n" for (lab,row,f),sp in recs))
        cfg={"engine_sha256":ENGINE_SHA,"net_sha256":TEACHER_SHA,"hash_mb":16,"threads":1,"search_params":PARAMS,
             "nodes":"progressive: 40000, relabel at 400000 if tactical best move or |score|>=150","source_manifest_sha256":sha(sel/"manifest.json")}
        man={"schema":1,"format":"BTDATA1","record_bytes":32,"rows":cnt,"files":files,"source_kind":"independent_human_games",
             "source_selection_sha256":cfg["source_manifest_sha256"],"teacher":cfg,"label_receipt_sha256":sha(lab_f),
             "learning_curve_subset":name,"status":"quarantine-awaiting-human-qc","release_approved":False}
        write_json(d/"manifest.json",man)
        write_json(d/"qc.json",{"pack_manifest_sha256":sha(d/"manifest.json"),"config":cfg,"rows":cnt,"progressive_label_qc":qc,
            "selection_exclusion_sha256":m["exclusion_sha256"],"excluded_game_hashes_sha256":m["excluded_game_hashes_sha256"],
            "label_qc_passed":False,"scope":"Teacher self-consistency vs 1M-node teacher and Stockfish control sample; not independent truth or release approval."})
        src=m["source_review"]
        write_json(d/"human-review-template.json",{"pack_manifest_sha256":sha(d/"manifest.json"),"source_kind":"independent_human_games",
            "source":src["source"],"license":src["license"],"reviewer":"","qc_report_sha256":sha(d/"qc.json"),"game_split_verified":False,
            "source_game_independence_verified":False,"holdout_exact_and_mirror_excluded":False,"label_qc_passed":False})
        print(name,cnt,sha(d/"manifest.json"),flush=True)
main()
