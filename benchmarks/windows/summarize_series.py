import argparse
import hashlib
import json
from pathlib import Path
import re
import statistics

from match import summarize


OPPONENTS = {
    "sf19-1800": "Stockfish 19, Profil 1800",
    "sf19-2400": "Stockfish 19, Profil 2400",
    "weiss2": "Weiss 2.0",
}


def format_elo(value):
    if isinstance(value, str):
        return value.replace("-inf", "−∞").replace("+inf", "+∞")
    return f"{value:+.2f}".replace(".", ",").replace("-", "−")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    root = args.directory
    log = (root / "search-bench.txt").read_text(encoding="utf-8-sig")
    bench = re.findall(r"^Depth (\d+) trial (\d+)\n.*?^Nodes searched: (\d+)\n"
                       r"Time \(ms\): (\d+)\nNPS: (\d+)$", log, re.M | re.S)
    print("| Tiefe | Suchknoten je Lauf | Median NPS | Minimum–Maximum NPS |")
    print("|---:|---:|---:|---:|")
    for depth, expected in (("5", 1548873), ("6", 7586499)):
        runs = [(int(trial), int(nodes), int(ms), int(nps))
                for d, trial, nodes, ms, nps in bench if d == depth]
        if [trial for trial, _, _, _ in runs] != list(range(1, 8)):
            raise ValueError(f"Expected seven complete bench runs at depth {depth}")
        if any(nodes != expected or ms < 1 or nps != nodes * 1000 // ms
               for _, nodes, ms, nps in runs):
            raise ValueError(f"Invalid bench signature at depth {depth}")
        rates = [nps for _, _, _, nps in runs]
        row = f"| {depth} | {expected:,} | {statistics.median(rates):,} | {min(rates):,}-{max(rates):,} |"
        print(row.replace(",", " "))
    print()
    print("| Referenz | Partien | W/D/L | Score | Δ Elo | 95-%-Intervall | Zeitverluste BT/Ref. |")
    print("|---|---:|---:|---:|---:|---|---:|")
    opening_bytes = None
    candidate_hash = (root / "blackthink.sha256").read_text(encoding="ascii").split()[0]
    for name, opponent in OPPONENTS.items():
        ms = root / name
        book = (ms / "openings.epd").read_bytes()
        if opening_bytes is None:
            opening_bytes = book
        elif book != opening_bytes:
            raise ValueError(f"Opening book differs for {opponent}")
        manifest = json.loads((ms / "manifest.json").read_text(encoding="utf-8"))
        if (manifest["candidate"]["sha256"] != candidate_hash
                or manifest["openings"]["sha256"] != hashlib.sha256(book).hexdigest()):
            raise ValueError(f"Artifact hash mismatch for {opponent}")
        result = summarize(ms / "games.pgn", book.decode("ascii").splitlines(), "5+0.05")
        if result["pairs"] != 36 or result != json.loads((ms / "result.json").read_text(encoding="utf-8")):
            raise ValueError(f"Result mismatch for {opponent}")
        w, d, loss = (result[k] for k in ("wins", "draws", "losses"))
        low, high = map(format_elo, result["elo_ci95"])
        clocks = result["time_forfeits"]
        rating = format_elo(result["elo_difference"])
        score = f"{100 * result['score']:.1f}".replace(".", ",")
        print(f"| {opponent} | {w+d+loss} | {w}/{d}/{loss} | {score} % | "
              f"{rating} | {low} bis {high} | {clocks['Candidate']}/{clocks['Reference']} |")


if __name__ == "__main__":
    main()
