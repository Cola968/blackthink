#!/usr/bin/env python3
"""Experimental fused game replay -> BTDATA1 pack. Does not launch self-play.

Exact two-stage dedup and ordering from export+pack; no JSONL position
intermediate. Every input game is replay-validated before accepting its rows.
The immutable raw game files remain the authoritative provenance.
"""
import argparse
import collections
import itertools
import json
import os
import sqlite3
import tempfile
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack, closing
from pathlib import Path

import nnue_data as nd
import nnue_pack as npk

_CTX = None


def init_worker(config, settings, excluded):
    global _CTX
    _CTX = config, settings, excluded


def prepare(job):
    idx, path = job
    config, settings, excluded = _CTX
    raw = Path(path).read_bytes()
    game = json.loads(raw)
    if game["index"] != idx:
        raise ValueError("missing or duplicate game index")
    events = []
    def on_sample(sample, board, move, fields):
        cp = sample["score_cp"]
        if game["result"] == "*" and not settings["include_unfinished"]:
            reason = "unfinished"
        elif board.is_check():
            reason = "check"
        elif board.is_capture(move) or move.promotion:
            reason = "tactical_bestmove"
        elif sample["mate"] is not None:
            reason = "mate"
        elif cp is None:
            reason = "missing_score"
        elif abs(cp) > settings["max_cp"]:
            reason = "large_score"
        else:
            lid = nd.digest(" ".join(fields[:4]).encode())
            if lid in excluded:
                reason = "opening_overlap"
            else:
                rec = npk.pack_board(board, cp, npk.wdl_of(nd.result_stm(game["result"], board.turn)), idx)
                shard = int(sample["position_id"][:16], 16) % settings["shards"]
                events.append((bytes.fromhex(lid), nd.phase(board), shard, rec))
                return
        events.append(reason)
    nd.validate_game(game, config, on_sample=on_sample)
    split = "validation" if int(nd.digest(f"{settings['seed']}:split:{idx}".encode())[:16],16)%100 < settings["validation_percent"] else "train"
    return idx, nd.digest(raw), split, events


def direct_pack(source, out, *, seed=0, validation_percent=10, shards=8,
                max_cp=1000, include_unfinished=False, exclude_openings=None, workers=1):
    source, out = Path(source).resolve(), Path(out).resolve()
    if out.exists() or not (1 <= shards <= 256 and 0 < validation_percent < 100 and
                           0 < max_cp <= 32767 and workers >= 1):
        raise ValueError("fresh output and valid export settings required")
    config_raw = (source/"config.json").read_bytes()
    config = json.loads(config_raw)
    opening_raw, excluded = nd.opening_positions(exclude_openings) if exclude_openings else (b"", set())
    paths = sorted((source/"games").glob("*.json"))
    if not paths or any(p != nd.game_path(source, i) for i,p in enumerate(paths)):
        raise ValueError("source must contain a contiguous immutable game snapshot")
    settings = dict(seed=seed, validation_percent=validation_percent, shards=shards,
                    max_cp=max_cp, include_unfinished=include_unfinished)
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".direct-pack-") as tmp:
        tmp = Path(tmp); final = tmp/"pack"; final.mkdir()
        counts = collections.Counter()
        filters = collections.Counter(); phases = collections.Counter(); games = []
        order = [(s,j) for s in ("train","validation") for j in range(shards)]
        with ExitStack() as stack:
            db = sqlite3.connect(tmp/"seen.sqlite")
            stack.callback(db.close)
            db.execute("PRAGMA journal_mode=MEMORY")
            db.execute("PRAGMA synchronous=OFF")
            db.execute("PRAGMA cache_size=-65536")
            db.execute("CREATE TABLE seen(key BLOB PRIMARY KEY) WITHOUT ROWID")
            streams = {k:stack.enter_context((tmp/f"{k[0]}-{k[1]:03d}.raw").open("wb")) for k in order}
            jobs = enumerate(map(str,paths))
            if workers > 1:
                pool = stack.enter_context(ProcessPoolExecutor(max_workers=workers,
                    initializer=init_worker,initargs=(config,settings,excluded)))
                def batches():
                    while batch := list(itertools.islice(jobs, max(32,workers*32))):
                        yield from pool.map(prepare,batch,chunksize=8)
                results = batches()
            else:
                init_worker(config,settings,excluded); results=map(prepare,jobs)
            for i, sha, split, events in results:
                games.append({"index":i,"sha256":sha})
                for event in events:
                    if isinstance(event,str):
                        filters[event]+=1;continue
                    lid,phase,shard,rec=event
                    if not db.execute("INSERT OR IGNORE INTO seen VALUES (?)",(lid,)).rowcount:
                        filters["duplicate"]+=1;continue
                    key=(split,shard);streams[key].write(rec);counts[key]+=1;phases[f"{split}:{phase}"]+=1
                if (i+1)%4096==0:db.commit()
            db.commit()
        # Network duplicates are removed in exactly the original pack order:
        # validation first, then train; shard order before game order.
        files=[]; black=duplicates=0
        with closing(sqlite3.connect(tmp/"network.sqlite")) as db:
            db.execute("PRAGMA journal_mode=MEMORY")
            db.execute("PRAGMA synchronous=OFF")
            db.execute("PRAGMA cache_size=-65536")
            db.execute("CREATE TABLE seen(key BLOB PRIMARY KEY) WITHOUT ROWID")
            for split,j in sorted(order,key=lambda k:(k[0]!="validation",k[1])):
                stem=f"{split}-{j:03d}";n=0
                with (tmp/(stem+".raw")).open("rb") as src,(final/(stem+".btd")).open("wb") as dst:
                    while block:=src.read(32*65536):
                        if len(block)%32:raise ValueError("truncated staged binary")
                        for off in range(0,len(block),32):
                            rec=block[off:off+32]
                            if not db.execute("INSERT OR IGNORE INTO seen VALUES (?)",(npk.network_key(rec),)).rowcount:
                                duplicates+=1;continue
                            dst.write(rec);n+=1;black+=rec[27]
                    dst.flush();os.fsync(dst.fileno())
                db.commit()
                files.append(dict(file=stem+".btd",split=split,rows=n,source_rows=counts[(split,j)],
                                  sha256=nd.file_digest(final/(stem+".btd"))))
        if (source/"config.json").read_bytes()!=config_raw or len(games)!=len(paths):
            raise ValueError("source snapshot changed")
        # Raw SHA256s bind the exact bytes that passed validation, without pretending
        # an intermediate JSONL exporter manifest exists.
        provenance=dict(schema=1,kind="direct-binary-replay",source_config=config,
                        source_config_sha256=nd.digest(nd.canonical(config).encode()),
                        games=games,export=settings,filters=dict(filters),phase_counts=dict(phases),
                        opening_exclusion_sha256=nd.digest(opening_raw) if exclude_openings else None,
                        opening_exclusion_positions=sorted(excluded),
                        validator_sha256=nd.file_digest(nd.__file__))
        nd.atomic_text(final/"direct-source.json",nd.canonical(provenance))
        rows={s:sum(f["rows"] for f in files if f["split"]==s) for s in ("train","validation")}
        total=sum(rows.values())
        manifest=dict(schema=1,format="BTDATA1",record_bytes=32,label_source="own",
                      source_manifest_sha256=nd.file_digest(final/"direct-source.json"),
                      source_manifest_file="direct-source.json",teacher_manifest_sha256=None,
                      packer_sha256=nd.file_digest(__file__),files=files,
                      dropped={"teacher_mate":0,"network_duplicate":duplicates},
                      dedup="network",rows=rows,stm_black_fraction=round(black/total,4) if total else None)
        nd.atomic_text(final/"manifest.json",nd.canonical(manifest))
        # Admission still requires independent pack verify + D1–D6 and parity.
        if out.exists():raise FileExistsError(out)
        final.rename(out)
    return manifest


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--seed",type=int,default=0);p.add_argument("--validation-percent",type=int,default=10)
    p.add_argument("--shards",type=int,default=8);p.add_argument("--max-cp",type=int,default=1000)
    p.add_argument("--include-unfinished",action="store_true");p.add_argument("--exclude-openings",type=Path)
    p.add_argument("--workers",type=int,default=1)
    a=p.parse_args()
    print(nd.canonical(direct_pack(**vars(a))),end="")
if __name__=="__main__":main()
