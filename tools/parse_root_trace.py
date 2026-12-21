#!/usr/bin/env python3
"""Convert Blackthink DiagRootTrace UCI info-string records to CSV (stdlib only)."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import TextIO

FIELDS = (
    "depth", "window_alpha", "window_beta", "key", "move", "rank", "picker",
    "hist", "see", "tt", "ttbound", "ttdepth", "ttscore", "ttmove",
    "raw_eval", "base_eval", "eval", "reduction", "firstdepth", "finaldepth",
    "researches", "result", "resultbound", "nodes",
)
ALIASES = {"alpha": "window_alpha", "beta": "window_beta"}


def parse_record(line: str) -> dict[str, str] | None:
    tokens = line.strip().split()
    if len(tokens) < 4 or tokens[:3] != ["info", "string", "btroot"]:
        return None
    values = tokens[3:]
    if len(values) % 2:
        return None
    record: dict[str, str] = {}
    for key, value in zip(values[0::2], values[1::2]):
        key = ALIASES.get(key, key)
        if key in record:
            return None
        record[key] = value
    if not set(FIELDS).issubset(record):
        return None
    return record


def convert(source: TextIO, destination: TextIO) -> int:
    writer = csv.DictWriter(destination, fieldnames=FIELDS, extrasaction="ignore")
    writer.writeheader()
    count = 0
    for line in source:
        record = parse_record(line)
        if record is None:
            continue
        writer.writerow(record)
        count += 1
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="UCI log file, or - for stdin")
    parser.add_argument("-o", "--output", default="-", help="CSV output path (default: stdout)")
    args = parser.parse_args()
    if args.input != "-" and args.output != "-" and Path(args.input).resolve() == Path(args.output).resolve():
        parser.error("input and output paths must differ")
    source = sys.stdin if args.input == "-" else Path(args.input).open(encoding="utf-8", errors="replace")
    destination = sys.stdout if args.output == "-" else Path(args.output).open("w", newline="", encoding="utf-8")
    try:
        convert(source, destination)
    finally:
        if source is not sys.stdin:
            source.close()
        if destination is not sys.stdout:
            destination.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
