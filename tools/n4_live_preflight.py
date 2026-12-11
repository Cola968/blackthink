#!/usr/bin/env python3
"""Fail-closed, offline Blackthink deployment check. Never starts lichess-bot.

No tokens, network traffic, packages or configuration mutations. Use with the
actual resolved executable/net paths and trusted hashes from the release manifest.
"""
import argparse
import hashlib
import json
from pathlib import Path
import queue
import re
import subprocess
import threading
import time


def sha256(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def checked_file(path, expected):
    if not re.fullmatch(r'[0-9a-fA-F]{64}', expected):
        raise ValueError('full SHA-256 required')
    path = Path(path).resolve(strict=True)
    if not path.is_file() or sha256(path) != expected.lower():
        raise ValueError(f'file hash mismatch: {path.name}')
    return path


def validate_loaded(lines, expected_hidden):
    if any('EvalFile rejected' in x for x in lines):
        raise ValueError('network rejected')
    loaded = [int(m[1]) for x in lines if (m := re.fullmatch(r'info string EvalFile loaded: hidden (\d+)', x))]
    if loaded != [expected_hidden]:
        raise ValueError('missing or wrong network-load confirmation')
    if not any(re.fullmatch(r'info string eval -?\d+ \(side to move, NNUE\)', x) for x in lines):
        raise ValueError('NNUE-only evaluation not confirmed')


def verify(binary, net, hidden, timeout=20):
    q = queue.Queue()
    transcript = []
    deadline = time.monotonic() + timeout
    with subprocess.Popen([str(binary)], cwd=binary.parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', bufsize=1) as proc:
        def read():
            for line in proc.stdout:
                q.put(line.strip())
            q.put(None)
        threading.Thread(target=read, daemon=True).start()
        def send(s):
            if '\r' in s or '\n' in s: raise ValueError('invalid command')
            proc.stdin.write(s + '\n'); proc.stdin.flush()
        def receive():
            try: line = q.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty as e: raise TimeoutError('UCI deadline') from e
            if line is None: raise RuntimeError('engine exited before preflight completed')
            transcript.append(line)
            return line
        def until(wanted):
            while receive() != wanted: pass
        try:
            send('uci'); until('uciok')
            options = {m[1].lower() for line in transcript if (m := re.match(r'option name (.+?) type ', line))}
            if not {'evalfile','evalmode','hash'} <= options: raise ValueError('required UCI options missing')
            send('setoption name Hash value 16')
            if 'threads' in options: send('setoption name Threads value 1')
            if 'ponder' in options: send('setoption name Ponder value false')
            send('setoption name EvalMode value nnue')
            send(f'setoption name EvalFile value {net}')
            send('isready'); until('readyok')
            send('position startpos'); send('eval'); send('isready'); until('readyok')
            validate_loaded(transcript, hidden)
            send('go depth 3')
            while True:
                line = receive()
                if line.startswith('bestmove '):
                    move = line.split()[1]
                    if not re.fullmatch(r'[a-h][1-8][a-h][1-8][qrbn]?', move): raise ValueError('invalid bestmove')
                    if not any(x.startswith('info depth 3 ') and ' pv ' in x for x in transcript): raise ValueError('search did not complete')
                    return {'bestmove':move, 'engine_options':sorted(options),'transcript':transcript}
        finally:
            if proc.poll() is None:
                try: send('quit'); proc.wait(timeout=2)
                except (OSError, subprocess.TimeoutExpired): proc.kill(); proc.wait()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine',required=True); p.add_argument('--engine-sha256',required=True)
    p.add_argument('--net',required=True); p.add_argument('--net-sha256',required=True)
    p.add_argument('--hidden',required=True,type=int)
    a=p.parse_args()
    try:
        binary=checked_file(a.engine,a.engine_sha256); net=checked_file(a.net,a.net_sha256)
        result=verify(binary,net,a.hidden)
        # Detect files changed during the check (not a continuous runtime attestation).
        checked_file(binary,a.engine_sha256); checked_file(net,a.net_sha256)
        print(json.dumps({'status':'PASS','engine_sha256':a.engine_sha256.lower(),'net_sha256':a.net_sha256.lower(),'hidden':a.hidden,**result},indent=2))
    except (OSError,ValueError,RuntimeError,TimeoutError) as e:
        p.exit(1,f'FAIL: {e}\n')

if __name__=='__main__': main()
