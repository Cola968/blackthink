#!/usr/bin/env python3
"""Fixed-sample paired engine tournament; one durable atomic file per completed pair."""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
from pathlib import Path
import platform
import sys

import chess
import chess.engine
import chess.pgn
from sprt import play


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def atomic(path, value):
    path = Path(path)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as f:
        f.write(value)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)


def configure(e, options, hash_mb):
    # python-chess manages Ponder and Chess960 itself.
    defaults = {"Hash": hash_mb, "Threads": 1, "Book": False,
                "OwnBook": False, "UCI_LimitStrength": False}
    for key, value in defaults.items():
        if key in e.options:
            e.configure({key: value})
    for key, value in options.items():
        if key not in e.options:
            raise ValueError(f"unsupported option: {key}")
        if key.lower() in ("uci_elo", "skill level", "uci_limitstrength") and value is not False:
            raise ValueError("strength-limited references are not allowed")
        if key.lower() == "threads" and value != 1:
            raise ValueError("reference must use one search thread")
        e.configure({key: value})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blackthink", action="append", required=True, metavar="NAME=PATH")
    ap.add_argument("--opponents", required=True)
    ap.add_argument("--eval-file", required=True)
    ap.add_argument("--openings", default="tools/openings/balanced_8ply.txt")
    ap.add_argument("--tc", default="10+0.1")
    ap.add_argument("--pairs", type=int, default=50)
    ap.add_argument("--concurrency", type=int, default=2)
    ap.add_argument("--hash", type=int, default=16)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    base, inc = (float(x) for x in a.tc.split("+"))
    openings = [x.strip() for x in Path(a.openings).read_text().splitlines()
                if x.strip() and not x.startswith("#")]
    if not 0 < a.pairs <= len(set(openings)) or a.concurrency < 1 or base <= 0 or inc < 0:
        ap.error("invalid count or time control")
    if len(openings) != len(set(openings)):
        ap.error("duplicate openings")
    for op in openings:
        b = chess.Board()
        for move in op.split():
            b.push_uci(move)
    versions = dict(x.split("=", 1) for x in a.blackthink)
    opponents = json.loads(Path(a.opponents).read_text())
    if len({o["id"] for o in opponents}) != len(opponents):
        ap.error("duplicate opponents")
    if any(not x.replace("-", "").replace("_","").isalnum() for x in list(versions) + [o["id"] for o in opponents]):
        ap.error("unsafe id")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pairs = out / "pairs"
    pairs.mkdir(exist_ok=True)
    manifest = {"tc": a.tc, "hash": a.hash, "pairs": a.pairs, "concurrency": a.concurrency,
                "opening_sha256": sha(a.openings), "python_chess": chess.__version__,
                "platform": platform.platform(), "processor": platform.processor(),
                "runner_sha256": sha(__file__), "game_loop_sha256": sha(Path(__file__).with_name("sprt.py")),
                "versions": {v: {"path": p, "sha256": sha(p), "eval_file": a.eval_file, "eval_sha256": sha(a.eval_file)} for v, p in versions.items()},
                "opponents": [dict(o, sha256=sha(o["command"][0])) for o in opponents]}
    m = out / "manifest.json"
    if m.exists() and json.loads(m.read_text()) != manifest:
        raise ValueError("resume manifest differs (use a fresh output directory)")
    if not m.exists():
        if any(pairs.iterdir()) or (out / "games.jsonl").exists():
            raise ValueError("refusing to mix unmanifested results")
        atomic(m, json.dumps(manifest, indent=2) + "\n")

    def run_pair(ver, opp, idx):
        target = pairs / f"{ver}__{opp['id']}__{idx:05d}.json"
        if target.exists():
            r = json.loads(target.read_text())
            if len(r["games"]) != 2 or {g["blackthink_white"] for g in r["games"]} != {True, False}:
                raise ValueError(f"invalid pair file {target}")
            return False
        recs, pgn = [], []
        for white in (True, False):
            with chess.engine.SimpleEngine.popen_uci(versions[ver], timeout=15) as cand:
                with chess.engine.SimpleEngine.popen_uci(opp["command"], timeout=15) as other:
                    configure(cand, {"EvalFile": a.eval_file}, a.hash)
                    configure(other, opp.get("options", {}), a.hash)
                    board, result, reason, forfeiter = play({"candidate": cand, "baseline": other}, white,
                                                           openings[idx], base, inc)
            s = {"1-0": 1., "0-1": 0., "1/2-1/2": .5}[result]
            pts = s if white else 1-s
            game = chess.pgn.Game.from_board(board)
            w, b = (ver, opp["id"]) if white else (opp["id"], ver)
            game.headers.update({"Event":"Blackthink calibration", "Round":f"{idx+1}.{1 if white else 2}",
                                 "White":w, "Black":b, "Result":result, "Termination":reason, "TimeControl":a.tc})
            recs.append({"version":ver,"opponent":opp["id"],"pair":idx,"opening":openings[idx],
                         "blackthink_white":white,"result":result,"blackthink_points":pts,
                         "termination":reason,"forfeit":forfeiter,"plies":board.ply(),"tc":a.tc})
            pgn.append(str(game))
        atomic(target, json.dumps({"games":recs,"pgn":pgn}) + "\n")
        return True

    def export():
        games, pgn = [], []
        for f in sorted(pairs.glob("*.json")):
            r = json.loads(f.read_text())
            games.extend(r["games"])
            pgn.extend(r["pgn"])
        atomic(out/"games.jsonl", "".join(json.dumps(g)+"\n" for g in games))
        atomic(out/"games.pgn", "\n\n".join(pgn)+"\n")
        return len(games)

    jobs = [(v,o,i) for i in range(a.pairs) for o in opponents for v in versions]
    print(f"{len(jobs)} pairs planned; {export()} games recorded",flush=True)
    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        futures = [ex.submit(run_pair,*job) for job in jobs]
        for f in cf.as_completed(futures):
            f.result()
            if len(list(pairs.glob("*.json"))) % 5 == 0:
                print(f"{export()}/{2*len(jobs)} games recorded",flush=True)
    print(f"complete: {export()} games",flush=True)


if __name__ == "__main__":
    main()
