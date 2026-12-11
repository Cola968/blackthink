#!/usr/bin/env python3
"""Read-only, isolated UCI position probes for own-net regression diagnosis.

Each budget/root restriction starts a fresh process. Results are hypotheses,
not objective labels, and must never be imported directly into training data.
"""
import argparse
import hashlib
import json
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def probe(binary, net, fen, nodes, timeout, root_move=None):
    lines = queue.Queue()
    transcript = []
    with subprocess.Popen([str(binary)], cwd=str(binary.parent), stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, encoding='utf-8', errors='replace', bufsize=1) as proc:
        def reader():
            for line in proc.stdout:
                lines.put(line.strip())
            lines.put(None)
        threading.Thread(target=reader, daemon=True).start()
        deadline = time.monotonic() + timeout
        def send(s):
            proc.stdin.write(s + '\n')
            proc.stdin.flush()
        def receive():
            try:
                line = lines.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty as e:
                raise TimeoutError('UCI deadline exceeded') from e
            if line is None:
                raise RuntimeError('engine exited early')
            transcript.append(line)
            if re.search(r'(load.*fail|failed.*(?:net|file)|error|cannot open)', line, re.I):
                raise RuntimeError(line)
            return line
        def until(token):
            while receive() != token:
                pass
        try:
            send('uci'); until('uciok')
            options = {m.group(1).lower() for line in transcript if (m := re.match(r'option name (.+?) type ', line))}
            if not {'evalfile', 'hash'} <= options:
                raise RuntimeError('required UCI options missing')
            send('setoption name Hash value 16')
            if 'threads' in options: send('setoption name Threads value 1')
            if 'ponder' in options: send('setoption name Ponder value false')
            if 'syzygypath' in options: send('setoption name SyzygyPath value <empty>')
            if 'evalmode' in options: send('setoption name EvalMode value nnue')
            send(f'setoption name EvalFile value {net}')
            send('isready'); until('readyok')
            if not any('evalfile loaded:' in line.lower() for line in transcript):
                raise RuntimeError('Blackthink did not confirm network loading')
            send('ucinewgame'); send('isready'); until('readyok')
            send(f'position fen {fen}')
            # UCI searchmoves goes last because it consumes the remaining tokens.
            send(f'go nodes {nodes}' + (f' searchmoves {root_move}' if root_move else ''))
            infos = []
            while True:
                line = receive()
                if line.startswith('bestmove '):
                    best = line.split()[1]
                    break
                m = re.search(r'\bscore (cp|mate) (-?\d+)', line)
                if line.startswith('info ') and m and ' pv ' in line and not re.search(r'\b(lowerbound|upperbound)\b', line):
                    info = {'kind': m[1], 'score': int(m[2]), 'pv': line.split(' pv ', 1)[1].split()}
                    for key in ('depth', 'nodes', 'time'):
                        v = re.search(r'\b' + key + r' (\d+)', line)
                        if v: info[key] = int(v[1])
                    infos.append(info)
            if root_move and best != root_move:
                raise RuntimeError(f'restricted root ignored: {best} != {root_move}')
            if not infos or infos[-1]['pv'][0] != best:
                raise RuntimeError('no matching exact completed PV')
            return {'budget': nodes, 'restricted': root_move, 'bestmove': best, **infos[-1], 'transcript': transcript}
        finally:
            if proc.poll() is None:
                try:
                    send('quit'); proc.wait(timeout=2)
                except (OSError, subprocess.TimeoutExpired):
                    proc.kill(); proc.wait()


def known_gate(row):
    expected = row['expected']
    candidates = [p for p in row['probes'] if p['budget'] == expected['budget'] and p['restricted'] is None]
    status = 'NOT_RUN'
    if candidates:
        status = 'PASS' if all(all(p.get(k) == expected[k] for k in ('bestmove', 'kind', 'score')) for p in candidates) else 'FAIL'
    return {'id': row['id'], 'expected': expected, 'status': status}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine', type=Path, required=True)
    p.add_argument('--net', type=Path, required=True)
    p.add_argument('--net-sha256', required=True)
    p.add_argument('--cases', type=Path, required=True)
    p.add_argument('--nodes', nargs='+', type=int, default=[40000, 200000, 1000000, 4000000])
    p.add_argument('--timeout', type=float, default=120)
    a = p.parse_args()
    binary, net = a.engine.resolve(strict=True), a.net.resolve(strict=True)
    if digest(net) != a.net_sha256.lower(): p.error('network hash mismatch')
    if any(n <= 0 for n in a.nodes) or a.timeout <= 0: p.error('invalid budget')
    cases = json.loads(a.cases.read_text(encoding='utf-8'))
    result = {'engine_sha256': digest(binary), 'net_sha256': digest(net), 'cases_sha256': digest(a.cases),
              'score_pov': 'side to move; cp and mate are separate', 'cases': []}
    for case in cases:
        fen = case['fen']
        if '\n' in fen or '\r' in fen: p.error('invalid FEN')
        played = case.get('played')
        if played and not re.fullmatch(r'[a-h][1-8][a-h][1-8][qrbn]?', played): p.error('invalid played move')
        row = {**case, 'probes': []}
        for n in a.nodes:
            for move in ([None, played] if played else [None]):
                row['probes'].append(probe(binary, net, fen, n, a.timeout, move))
        result['cases'].append(row)
    result['known_regressions'] = [known_gate(row) for row in result['cases'] if 'expected' in row]
    print(json.dumps(result, indent=2))
    if any(g['status'] == 'FAIL' for g in result['known_regressions']):
        sys.exit(1)


if __name__ == '__main__':
    main()
