#!/usr/bin/env python3
"""Write the complete 25-byte BTDATA1 identity keys (hex, one per line) of every assessment/opening position that must stay out of N6 training:
504 development suite, original Lichess regression positions, prospective 515 suite, critical list, and ALL prefixes of the 400 balanced 8-ply openings.
usage: n6_make_exclusion_keys.py OUT.hex SRC... (csv with fen column | json list with fen | txt with FEN lines | openings txt with UCI moves)"""
import csv, json, struct, sys, hashlib
import chess

def key(b):
    nib = bytearray(16)
    for i, sq in enumerate(chess.scan_forward(b.occupied)):
        c = (0 if b.color_at(sq) else 6) + b.piece_type_at(sq) - 1
        nib[i // 2] |= c << (4 * (i % 2))
    return struct.pack("<Q", int(b.occupied)) + bytes(nib) + bytes([int(not b.turn)])

keys = {}; src_counts = {}
for p in sys.argv[2:]:
    n0 = len(keys); text = open(p, encoding="utf-8-sig").read()
    if p.endswith(".csv"): fens = [r["fen"] for r in csv.DictReader(text.splitlines())]; boards = [chess.Board(f) for f in fens]
    elif p.endswith(".json"):
        j = json.loads(text)
        if isinstance(j, dict): j = j["detail"] if isinstance(j["detail"], list) else list(j["detail"].values())
        boards = [chess.Board(r["fen"]) for r in j if isinstance(r, dict) and r.get("fen")]
    else:
        boards = []
        for l in text.splitlines():
            l = l.strip()
            if not l or l.startswith("#"): continue
            head, _, moves = l.partition("|")
            try: b = chess.Board(head.strip()) if "/" in head else chess.Board()
            except ValueError: b = chess.Board()
            boards.append(b.copy())
            for mv in (moves if "/" in head else l).split():
                try: b.push_uci(mv)
                except ValueError: break
                boards.append(b.copy())
    for b in boards: keys[key(b)] = 1
    src_counts[p] = {"boards": len(boards), "new_unique": len(keys) - n0}
open(sys.argv[1], "w").write("\n".join(sorted(k.hex() for k in keys)) + "\n")
print(json.dumps({"unique_keys": len(keys), "sources": src_counts, "sha256": hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()}, indent=1))
