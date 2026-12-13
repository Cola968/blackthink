#!/usr/bin/env python3
"""Persistent exact fresh-label cache and duplicate elimination.
Only identical full FEN + binary + NNUE + nodes + hash + fresh policy.
No near-duplicate reuse, no retain-state reuse, no cross-teacher reuse.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from n6_label_blocks import block_iter,sha,validate,durable,replace_retry

def pinned(a):
    return {"schema":"exact-fresh-label-cache-v1","engine_sha256":sha(a.engine),
            "net_sha256":sha(a.net),"nodes":a.nodes,"hash":a.hash,"policy":a.policy}

def connect(a,cfg):
    a.cache.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(a.cache,timeout=60)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("CREATE TABLE IF NOT EXISTS metadata (id INTEGER PRIMARY KEY CHECK(id=1), config TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS labels (fen BLOB PRIMARY KEY, payload BLOB NOT NULL) WITHOUT ROWID")
    value=json.dumps(cfg,sort_keys=True)
    with db:
        db.execute("INSERT OR IGNORE INTO metadata VALUES (1,?)",(value,))
    if db.execute("SELECT config FROM metadata WHERE id=1").fetchone()[0]!=value:
        db.close();raise ValueError("cache teacher/config mismatch; use separate database")
    return db

def lines(raw):
    for line in raw.splitlines():
        id,fen=line.split(b"\t",1)
        if len(fen.split())!=6:raise ValueError("full FEN required")
        yield int(id),fen

def import_blocks(a,db,cfg):
    root=a.campaign;mp=root/"manifest.json";mb=mp.read_bytes();m=json.loads(mb)
    if m.get("schema")!="native-fen-fresh-v1" or any(m.get(k)!=cfg[k] for k in ("engine_sha256","net_sha256","nodes","hash","policy")):
        raise ValueError("campaign teacher/config mismatch")
    before=sha(a.input)
    if before!=m["input_sha256"]:raise ValueError("campaign input mismatch")
    config_sha=hashlib.sha256(mb).hexdigest();size=m["block_rows"]
    imported=duplicates=blocks=0
    # Commit only after the full verification, including final provenance checks.
    # A conflict or changed source rolls back the entire import.
    with db:
        for i,ids,raw in block_iter(a.input,size):
            p=root/f"block-{i:09}.tsv";r=p.with_suffix(".json")
            if not r.exists():continue
            output=p.read_bytes()
            expected={"config_sha256":config_sha,"job_sha256":hashlib.sha256(raw).hexdigest(),
                      "rows":len(ids),"labels_sha256":hashlib.sha256(output).hexdigest()}
            if json.loads(r.read_text())!=expected:raise ValueError(f"receipt mismatch {i}")
            validate(output,ids)
            for (_,fen),label in zip(lines(raw),output.splitlines()):
                payload=label.split(b"\t",1)[1]
                cur=db.execute("INSERT OR IGNORE INTO labels VALUES (?,?)",(fen,payload))
                if cur.rowcount:imported+=1
                else:
                    if db.execute("SELECT payload FROM labels WHERE fen=?",(fen,)).fetchone()[0]!=payload:
                        raise ValueError("conflicting exact labels; cache quarantine")
                    duplicates+=1
            blocks+=1
        if sha(a.input)!=before or mp.read_bytes()!=mb or pinned(a)!=cfg:
            raise ValueError("input/teacher changed during import; quarantine")
    return {"imported":imported,"duplicates":duplicates,"verified_blocks":blocks}

def output_jobs(a,db,cfg,materialize):
    if a.out.exists() or a.out.with_suffix(a.out.suffix+".json").exists():raise FileExistsError(a.out)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    before=sha(a.input)
    # Unique missing FENs use a disk-backed temporary sqlite table.
    db.execute("PRAGMA temp_store=FILE")
    db.execute("CREATE TEMP TABLE seen (fen BLOB PRIMARY KEY) WITHOUT ROWID")
    count=hits=duplicates=missing=0
    fd,tmp=tempfile.mkstemp(prefix=a.out.name+".",suffix=".tmp",dir=a.out.parent)
    try:
        # Keep a read snapshot while planning; other importers cannot change it.
        db.execute("BEGIN")
        with os.fdopen(fd,"wb",buffering=1024*1024) as f:
            for _,_,raw in block_iter(a.input,2000):
                for i,fen in lines(raw):
                    count+=1
                    found=db.execute("SELECT payload FROM labels WHERE fen=?",(fen,)).fetchone()
                    if found:
                        hits+=1
                        if materialize:f.write(str(i).encode()+b"\t"+found[0]+b"\n")
                    elif materialize:raise ValueError(f"missing exact label ID {i}")
                    else:
                        cur=db.execute("INSERT OR IGNORE INTO seen VALUES (?)",(fen,))
                        if cur.rowcount:
                            missing+=1;f.write(str(i).encode()+b"\t"+fen+b"\n")
                        else:duplicates+=1
            f.flush();os.fsync(f.fileno())
        db.commit()
        if not count or sha(a.input)!=before or pinned(a)!=cfg:raise ValueError("empty/changed input")
        report={"config":cfg,"input_sha256":before,"rows":count,"cache_hits":hits,
                "duplicate_missing":duplicates,"new_searches":missing,
                "output_sha256":sha(Path(tmp)),
                "state":"quarantine-complete" if materialize else "missing-jobs-plan",
                "release_approved":False}
        replace_retry(tmp,a.out)
        durable(a.out.with_suffix(a.out.suffix+".json"),(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
    finally:
        if db.in_transaction:db.rollback()
        if os.path.exists(tmp):os.unlink(tmp)
        db.execute("DROP TABLE IF EXISTS seen")
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("mode",choices=("plan","ingest","materialize"))
    for name in ("engine","net","input","cache"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--campaign",type=Path);p.add_argument("--out",type=Path)
    p.add_argument("--nodes",type=int,default=40000);p.add_argument("--hash",type=int,default=16)
    p.add_argument("--policy",choices=("fresh","fresh-sparse"),default="fresh")
    p.add_argument("--train-only-confirmed",action="store_true")
    a=p.parse_args()
    if not a.train_only_confirmed:p.error("own training-only input required")
    if a.nodes<1 or not 1<=a.hash<=1024 or (a.mode=="ingest" and a.campaign is None) or (a.mode!="ingest" and a.out is None):p.error("configuration")
    cfg=pinned(a);db=connect(a,cfg)
    try:report=import_blocks(a,db,cfg) if a.mode=="ingest" else output_jobs(a,db,cfg,a.mode=="materialize")
    finally:db.close()
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
