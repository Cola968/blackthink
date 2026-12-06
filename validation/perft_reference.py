import argparse
import re
import subprocess


CASES = (
    ("startpos", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
     [20, 400, 8902, 197281, 4865609]),
    ("Kiwipete", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
     [48, 2039, 97862, 4085603]),
    ("Position 3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
     [14, 191, 2812, 43238, 674624]),
    ("Position 4", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
     [6, 264, 9467, 422333]),
    ("Position 4 mirrored", "r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1",
     [6, 264, 9467, 422333]),
    ("Position 5", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
     [44, 1486, 62379, 2103487]),
    ("Position 6", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
     [46, 2079, 89890, 3894594]),
)


def divide(output, total_pattern):
    root = {}
    for move, nodes in re.findall(r"^([a-h][1-8][a-h][1-8][nbrq]?): (\d+)\s*$", output, re.M):
        if move in root:
            raise ValueError(f"Duplicate perft move {move}")
        root[move] = int(nodes)
    total = int(re.search(total_pattern, output, re.M)[1])
    if sum(root.values()) != total:
        raise ValueError(f"Per-move counts do not sum to {total}")
    return total, root


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("blackthink")
    parser.add_argument("stockfish")
    args = parser.parse_args()
    count = 0
    for name, fen, values in CASES:
        for depth, expected in enumerate(values, 1):
            output = subprocess.check_output([args.blackthink, str(depth), fen], text=True, timeout=60)
            actual = divide(output, r"^Nodes: (\d+)")
            reference = subprocess.check_output(
                [args.stockfish], input=f"position fen {fen}\ngo perft {depth}\nquit\n",
                text=True, timeout=60,
            )
            stockfish = divide(reference, r"^Nodes searched: (\d+)")
            if actual != stockfish or actual[0] != expected:
                raise SystemExit(f"{name}, depth {depth}: {actual}, Stockfish: {stockfish}, expected: {expected}")
            print(f"{name}, depth {depth}: {expected}")
            count += 1
    print(f"PASS: {count} totals and complete root divides")


if __name__ == "__main__":
    main()
