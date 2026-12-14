#!/usr/bin/env python3
"""Verify the Move Overhead effect on 12 ms (movetime 12) searches and repeat the GuardRootLMR 12 ms samples with Move Overhead 0.
Read-only; needs exclusive CPU. Overhead 30 (UCI default) is included only to reproduce the shallow depths."""
import chess, chess.engine, json, hashlib, sys
exe, net, out = sys.argv[1:4]
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
fens = {138: ('5r2/r4pk1/qp1Qp2p/1b1n4/p2P2NN/4P1P1/1P3P1P/R5K1 b - - 0 33', 'b5d3'),
        149: ('r2r3k/3PQ1pp/4B3/8/8/p1n2qP1/2R2P1P/R5K1 w - - 11 46', 'e6h3'),
        251: ('r2r2k1/1p2pp1p/1p2b1p1/8/4P3/1NP2PP1/nKP3BP/3R3R b - - 1 18', 'd8c8')}
res = {"exe_sha256": sha(exe), "net_sha256": sha(net), "runs": {}}
for ov in (30, 0):
    e = chess.engine.SimpleEngine.popen_uci(exe, timeout=60)
    try:
        e.configure({'Threads': 1, 'Hash': 128, 'Move Overhead': ov, 'OwnBook': False, 'EvalFile': net})
        for g in (0, 1):
            e.configure({'GuardRootLMR': g})
            for i, (f, ref) in fens.items():
                b = chess.Board(f); r = []
                for _ in range(5):
                    info = e.analyse(b, chess.engine.Limit(time=0.012), game=object(), info=chess.engine.INFO_ALL)
                    pv = info.get('pv')
                    r.append([pv[0].uci() if pv else None, info.get('depth'), info.get('nodes')])
                res["runs"][f"ov{ov}_guard{g}_{i}"] = {"ref": ref, "samples": r}
                print(f"overhead {ov:2d} Guard={g} idx {i} ref {ref}: " + " ".join(f"{m}/d{d}/{n}" for m, d, n in r), flush=True)
    finally:
        e.quit()
json.dump(res, open(out, 'w'), indent=1)
print("DONE", flush=True)
