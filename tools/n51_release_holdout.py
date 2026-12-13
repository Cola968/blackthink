#!/usr/bin/env python3
"""Prospective independent positions and paired gross-error scoring.
Run on the quiet test machine only, not during the current SPRT.
Python dependencies: python-chess, numpy (audit).
"""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import random
import struct
import chess
import chess.engine
import chess.pgn


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def key(board):
    """BTDATA1 identity (same as N5 selector), excluding rights and clocks."""
    nib = bytearray(16)
    for i, sq in enumerate(chess.scan_forward(board.occupied)):
        c = (0 if board.color_at(sq) else 6) + board.piece_type_at(sq) - 1
        nib[i // 2] |= c << (4 * (i % 2))
    return struct.pack("<Q", int(board.occupied)) + bytes(nib) + bytes([int(not board.turn)])


def rows(path):
    with Path(path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_new(path, data):
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def freeze(a):
    exclusions = {key(chess.Board(r["fen"])) for p in a.exclude for r in rows(p)}
    rng = random.Random(a.seed)
    seen, groups = set(), collections.defaultdict(list)
    for p in a.pgn:
        with Path(p).open(encoding="utf-8", errors="strict") as f:
            while (g := chess.pgn.read_game(f)) is not None:
                if g.errors or g.headers.get("Result") not in {"1-0", "0-1", "1/2-1/2"}:
                    continue
                moves = list(g.mainline_moves())
                gid = hashlib.sha256((g.board().fen()+" "+" ".join(m.uci() for m in moves)).encode()).hexdigest()
                if gid in seen:
                    continue
                seen.add(gid)
                b = g.board()
                eligible, contaminated = [], False
                for ply, m in enumerate(moves, 1):
                    b.push(m)
                    k = key(b)
                    if k in exclusions:
                        contaminated = True
                    if ply < 24 or b.is_game_over() or b.legal_moves.count() < 5:
                        continue
                    # Phase based only on material, never old candidate scores.
                    phase = "endgame" if b.occupied.bit_count() <= 14 else "middlegame"
                    eligible.append((phase, b.turn, k, b.fen(), ply))
                if not contaminated and eligible:
                    rng.shuffle(eligible)
                    strata_seen=set()
                    for phase, turn, k, fen, ply in eligible:
                        # Give this game a chance in each stratum, but use at most one overall.
                        if (phase, turn) not in strata_seen:
                            strata_seen.add((phase,turn))
                            groups[phase, turn].append((gid, k, fen, ply, str(p)))
    for group in groups.values():
        rng.shuffle(group)
    used_games, used_pos, picked = set(), set(), []
    # 515: 344 middlegame, 171 endgame; nearly balanced by side.
    quotas = {("middlegame", True):172, ("middlegame", False):172,
              ("endgame", True):86, ("endgame", False):85}
    # Scarce strata first, no result-based selection.
    for phase, turn in sorted(quotas, key=lambda x:len(groups[x])/quotas[x]):
        n = quotas[phase, turn]
        for gid,k,fen,ply,source in groups[phase,turn]:
            if gid in used_games or k in used_pos:
                continue
            used_games.add(gid); used_pos.add(k)
            picked.append(dict(fen=fen, phase=phase, game_sha256=gid, ply=ply,
                               source=Path(source).parent.name+"/"+Path(source).name))
            n -= 1
            if not n:
                break
        if n:
            raise SystemExit(f"Insufficient unique games in {phase}/{turn}: {n} missing")
    rng.shuffle(picked)
    with Path(a.out).open("x", encoding="utf-8", newline="") as f:
        w=csv.DictWriter(f, fieldnames=picked[0].keys()); w.writeheader(); w.writerows(picked)
    write_new(a.out+".manifest.json", {"positions":len(picked),"seed":a.seed,"suite_sha256":sha(a.out),
              "sources":[{"name":Path(p).parent.name+"/"+Path(p).name,"sha256":sha(p)} for p in a.pgn],
              "excluded_suites":[{"name":Path(p).name,"sha256":sha(p)} for p in a.exclude],
              "training_overlap_verified":False})
    print("Frozen",len(picked),"positions; training audit still required")


def audit(a):
    import numpy as np
    keys = [key(chess.Board(r["fen"])) for r in rows(a.suite)]
    if len(keys) != 515 or len(set(keys)) != 515:
        raise SystemExit("Require 515 unique BTDATA1 identities")
    targets=np.array(keys,dtype="V25")
    found, provenance = set(), []
    for pack in map(Path,a.pack):
        manifest=pack/"manifest.json"
        m=json.loads(manifest.read_text())
        if m["format"]!="BTDATA1" or m["record_bytes"]!=32 or not m["files"]:
            raise ValueError(f"Bad manifest {pack}")
        count=0
        for e in m["files"]:
            file=pack/e["file"]
            if file.stat().st_size != e["rows"]*32 or sha(file)!=e["sha256"]:
                raise ValueError(f"Corrupt shard {file}")
            if not e["rows"]:
                continue
            rec=np.memmap(file,dtype=np.uint8,mode="r",shape=(e["rows"],32))
            for start in range(0,len(rec),250000):
                chunk=rec[start:start+250000]
                kk=np.ascontiguousarray(np.concatenate((chunk[:,:24],chunk[:,27:28]),axis=1)).view("V25").ravel()
                hits=np.isin(kk,targets)
                found.update(bytes(x) for x in kk[hits])
            count+=len(rec)
        provenance.append({"pack":str(pack),"manifest_sha256":sha(manifest),"rows":count})
    report={"suite_sha256":sha(a.suite),"positions":len(keys),"packs":provenance,
            "overlaps":len(found),"pass":not found,
            "note":"Only supplied pack manifests verified; operator must supply every ancestor training/validation pack."}
    write_new(a.out,report)
    if found:
        raise SystemExit(f"Rejected: {len(found)} overlapping positions")
    print("No overlaps in supplied packs",sum(p["rows"] for p in provenance))


def cp(info, turn):
    s=info["score"].pov(turn).score(mate_score=10000)
    if s is None:
        raise ValueError("Missing score")
    return s


def checked_move(engine,b,limit):
    result=engine.play(b,limit,game=object(),info=chess.engine.INFO_ALL)
    if result.move not in b.legal_moves:
        raise ValueError("Illegal or missing bestmove")
    pv=result.info.get("pv",[])
    if pv and pv[0]!=result.move:
        raise ValueError("PV and bestmove disagree")
    return result.move, bool(pv)


def judge(ref,b,choices):
    def eval(n,move=None):
        opts={} if move is None else {"root_moves":[move]}
        return cp(ref.analyse(b,chess.engine.Limit(nodes=n),game=object(),**opts),b.turn)
    best=eval(100000)
    initial={m:eval(100000,m) for m in choices}
    if max(best,*initial.values()) - min(initial.values()) >= 120:
        best=eval(500000)
        values={m:eval(500000,m) for m in choices}
    else:
        values=initial
    # The unrestricted search is itself finite; do not score any chosen move
    # worse than another chosen move which the judge evaluated higher.
    best=max(best,*values.values())
    return best,values


def score(a):
    audit=json.loads(Path(a.audit).read_text())
    if not audit["pass"] or audit["suite_sha256"]!=sha(a.suite) or not audit["packs"]:
        raise SystemExit("Missing or stale leakage audit")
    suite=rows(a.suite)
    if len(suite)!=515 or len({key(chess.Board(r["fen"])) for r in suite})!=515:
        raise SystemExit("Not a 515-position suite")
    cfg=json.loads(Path(a.config).read_text())
    # Example config uses explicit executable, net and UCI flags per arm.
    from contextlib import ExitStack
    with ExitStack() as stack:
        engines={}
        hashes={}
        for name in ("reference","baseline","candidate"):
            spec=cfg[name]
            e=stack.enter_context(chess.engine.SimpleEngine.popen_uci(str(Path(spec["exe"]).resolve()),timeout=60))
            if name=="reference" and "stockfish" not in e.id.get("name","").lower():
                raise ValueError("Independent Stockfish judge required")
            opts={"Threads":1,"Hash":128}
            if name!="reference":
                opts.update({"Move Overhead":0,"OwnBook":False,"EvalFile":str(Path(spec["net"]).resolve())})
            opts.update(spec.get("options",{}))
            if opts["Threads"]!=1 or opts["Hash"]!=128 or (name!="reference" and
               (opts["Move Overhead"]!=0 or opts["OwnBook"] is not False or
                Path(opts["EvalFile"]).resolve()!=Path(spec["net"]).resolve())):
                raise ValueError("Inconsistent test settings")
            e.configure(opts)
            engines[name]=e
            hashes[name]={"exe":sha(spec["exe"]),"id":e.id,"options":opts}
            if name!="reference": hashes[name]["net"]=sha(spec["net"])
        limits={"25k":chess.engine.Limit(nodes=25000),"12ms":chess.engine.Limit(time=.012)}
        report={"suite_sha256":sha(a.suite),"audit_sha256":sha(a.audit),"engines":hashes,"results":{}}
        # Only one engine computes at a time; no external time test should be running.
        for mode,limit in limits.items():
            items=[]
            for row in suite:
                b=chess.Board(row["fen"])
                if not b.is_valid(): raise ValueError("Invalid FEN")
                selected={n:checked_move(engines[n],b,limit) for n in ("baseline","candidate")}
                best,values=judge(engines["reference"],b,{x[0] for x in selected.values()})
                items.append({"fen":b.fen(),"judge_best":best,**{
                    n:{"move":m.uci(),"completed_pv":pv,"loss_cp":best-values[m],
                       "gross":best>=-150 and best-values[m]>=150}
                    for n,(m,pv) in selected.items()}})
            report["results"][mode]={"rows":items,"gross":{n:sum(r[n]["gross"] for r in items) for n in selected},
               "no_pv":{n:sum(not r[n]["completed_pv"] for r in items) for n in selected}}
        write_new(a.out,report)
        print({m:r["gross"] for m,r in report["results"].items()})


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest="cmd",required=True)
    f=sub.add_parser("freeze"); f.add_argument("--pgn",nargs="+",required=True); f.add_argument("--exclude",nargs="+",required=True)
    f.add_argument("--seed",type=int,default=20261213); f.add_argument("--out",required=True)
    u=sub.add_parser("audit"); u.add_argument("--suite",required=True); u.add_argument("--pack",nargs="+",required=True); u.add_argument("--out",required=True)
    s=sub.add_parser("score"); s.add_argument("--suite",required=True); s.add_argument("--audit",required=True); s.add_argument("--config",required=True); s.add_argument("--out",required=True)
    a=p.parse_args(); globals()[a.cmd](a)


if __name__=="__main__":
    main()
