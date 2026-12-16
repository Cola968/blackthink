#!/usr/bin/env python3
"""Full scan of a BTDATA1 pack for exact or mirrored network keys of test positions (504, 515, sealed 600, 512 study, any extra CSV).
Read-only. Writes an exclusion index (shard,row) for rows that must not be used for training, and aggregate counts.
usage: n6_pack_suite_scan.py pack_dir out.json out_exclusions.npz suite1.csv suite2.csv ..."""
import sys,json,csv
from pathlib import Path
import numpy as np
from n6_training_reference import pack_fen,key_record
from n6_human_pack import mirror_fen_key
pack,out,outnpz,suites=Path(sys.argv[1]),sys.argv[2],sys.argv[3],[Path(p) for p in sys.argv[4:]]
keys={};names={}
for s in suites:
    n=0
    for r in csv.DictReader(open(s,encoding="utf-8-sig",newline="")):
        for k,t in ((key_record(pack_fen(r["fen"])),"exact"),(mirror_fen_key(r["fen"]),"mirror")):
            keys.setdefault(k,[]).append((s.name,t));n+=1
    names[s.name]=n
occ=np.array(sorted({int.from_bytes(k[:8],"little") for k in keys}),dtype=np.uint64)
man=json.loads((pack/"manifest.json").read_text());res={"suites":names,"distinct_keys":len(keys),"shards":{},"matches_total":0}
excl=[];per_suite={}
for e in man["files"]:
    a=np.memmap(pack/e["file"],dtype=np.uint8,mode="r").reshape(-1,32)
    assert a.shape[0]==e["rows"]
    o=np.ascontiguousarray(a[:,:8]).view("<u8").reshape(-1)
    cand=np.nonzero(np.isin(o,occ))[0];hit=0
    for i in cand:
        r=bytes(a[i]);k=r[:24]+r[27:28]
        if k in keys:
            hit+=1;excl.append((e["file"],int(i)))
            for s,t in keys[k]:per_suite[f"{s}:{t}"]=per_suite.get(f"{s}:{t}",0)+1
    res["shards"][e["file"]]={"rows":e["rows"],"occ_candidates":int(len(cand)),"key_matches":hit};res["matches_total"]+=hit
    print(e["file"],e["rows"],len(cand),hit,flush=True)
res["rows_total"]=sum(v["rows"] for v in res["shards"].values());res["match_by_suite"]=per_suite
res["note"]="Rows listed in the exclusion index must be dropped before any training use; network key = occupancy+pieces+side (castling/ep/clocks ignored)."
files=np.array([f for f,_ in excl]);rows=np.array([r for _,r in excl],dtype=np.int64)
np.savez(outnpz,files=files,rows=rows)
Path(out).write_text(json.dumps(res,indent=1));print(json.dumps({k:v for k,v in res.items() if k!="shards"}))
