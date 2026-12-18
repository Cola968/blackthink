#!/usr/bin/env python3
"""CPU-gated default-parity and one-option UCI smoke tests.

This replaces the earlier pipe-and-immediate-quit approach. Each probe waits
for a completed UCI bestmove before process shutdown; do not run it during a
reserved measurement/training window.

Usage:
  python tests/test_default_off_options.py RC1_EXE CAND_EXE NET [nodes=30000]
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROBE = HERE / "uci_fixed_node_gate.py"

FENS = [
    "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    "r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P1B2/2PBPN2/PP1N1PPP/R2Q1RK1 w - - 0 9",
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1",
    "rnbqkb1r/pp1p1ppp/4pn2/2p5/2PP4/2N5/PP2PPPP/R1BQKBNR w KQkq - 0 4",
    "r2q1rk1/ppp2ppp/2n1bn2/3pp3/1b2P3/2NP1N2/PPP1BPPP/R1BQ1RK1 w - - 0 8",
    "2rr3k/pp3pp1/1nnqbN1p/3pN3/2pP4/2P3Q1/PPB4P/R4RK1 w - - 0 1",
    "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
    "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",
]

# Each option is set alone after the engine has advertised its UCI declaration.
# This is a legality/handshake smoke test, not a claim that the option changes play.
OPTIONS = [
    "IIR=1", "TTEval=1", "TTEval=2", "ImprovingFallback=1",
    "RFPImp=1", "NMPEvalR=200", "FutLmr=1", "HistPrune=1",
    "LmrAdapt=1", "ContHist=1", "LmrHist=1", "BadCaptOrder=1",
    "BadCaptOrder=2", "CaptHist=1", "Singular=1", "ProbCut=1",
    "LMP=1", "LmrCut=1", "LmrFrac=1", "Razor=1", "QDelta=1",
    "LiteLegal=1", "QStaleLazy=1",
]


def run_probe(exe: str, net: str, fen: str, nodes: int, option: str | None = None):
    cmd = [
        sys.executable, str(PROBE), exe, "--net", net, "--fen", fen,
        "--nodes", str(nodes), "--hash-mb", "16", "--timeout", "60",
    ]
    if option:
        cmd += ["--option", option]
    completed = subprocess.run(cmd, capture_output=True, text=True, timeout=70)
    if completed.returncode:
        raise RuntimeError(
            f"UCI probe failed for {exe}, {option or 'defaults'}: "
            f"{completed.stderr or completed.stdout}"
        )
    lines = [line for line in completed.stdout.splitlines() if line.startswith("{")]
    if not lines:
        raise RuntimeError(f"probe returned no JSON result: {completed.stdout}")
    return json.loads(lines[-1])


def signature(result):
    return tuple(result.get(k) for k in
                 ("bestmove", "score_kind", "score", "depth", "seldepth", "nodes"))


def main() -> int:
    if len(sys.argv) not in (4, 5):
        raise SystemExit(__doc__)
    rc1, candidate, net = sys.argv[1:4]
    nodes = int(sys.argv[4]) if len(sys.argv) == 5 else 30000
    errors = 0

    for fen in FENS:
        baseline = run_probe(rc1, net, fen, nodes)
        actual = run_probe(candidate, net, fen, nodes)
        if signature(baseline) != signature(actual):
            errors += 1
            print("DEFAULT MISMATCH", fen, signature(baseline), signature(actual))
    print(f"default parity: {len(FENS) - errors}/{len(FENS)}")

    option_failures = 0
    for option in OPTIONS:
        for fen in FENS:
            try:
                run_probe(candidate, net, fen, min(nodes, 10000), option)
            except Exception as exc:
                errors += 1
                option_failures += 1
                print("OPTION SMOKE FAIL", option, fen, exc)

    total = len(FENS) * len(OPTIONS)
    print(f"option smoke: {total - option_failures}/{total}")
    print("RESULT", "PASS" if errors == 0 else f"FAIL ({errors})")
    return 0 if errors == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
