#!/usr/bin/env python3
"""Owner order 2026-12-20: re-activate Blackthink on Lichess with Gen13 c0, 2 threads, 256 MB hash, ONE game at a time.
Edits ONLY the engine block, uci_options and challenge/matchmaking limits of lichess-bot/config.yml (token line untouched, never read/printed). Backup first.  Idempotent."""
import re, shutil, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); CFG = W / 'lichess-bot' / 'config.yml'; E = W / 'blackthink-publish' / 'lichess' / 'engines' / 'gen13-c0'
BK = W / 'blackthink-publish' / 'lichess' / 'config-backups'
def main():
    s = CFG.read_text(encoding='utf-8'); BK.mkdir(exist_ok=True)
    b = BK / f'config.yml.pre-gen13c0-{time.strftime("%Y%m%d-%H%M%S")}'
    if not list(BK.glob('config.yml.pre-gen13c0-*')): shutil.copyfile(CFG, b)
    def sub(pat, rep, cnt=1, flags=re.M):
        nonlocal s
        s, n = re.subn(pat, lambda m: rep, s, count=0, flags=flags)
        if n != cnt: sys.exit(f'pattern {pat!r} matched {n} times (expected {cnt}); config unchanged')
    sub(r'^(  dir: ).*$', '  dir: ' + str(E)); sub(r'^(  working_dir: ).*$', '  working_dir: ' + str(E))
    sub(r'^    Hash: \d+$', '    Hash: 256'); sub(r'^    Move Overhead: \d+$', '    Move Overhead: 100'); sub(r'^    EvalFile: .*$', '    EvalFile: ' + str(E / 'blackthink.bnn'))
    if not re.search(r'^    Threads: ', s, re.M): sub(r'^    Hash: 256$', '    Hash: 256\n    Threads: 2')
    else: sub(r'^    Threads: \d+$', '    Threads: 2')
    sub(r'^  concurrency: \d+$', '  concurrency: 1'); sub(r'^  games_reserved_for_humans: \d+$', '  games_reserved_for_humans: 0')
    sub(r'^  max_base: \d+$', '  max_base: 900'); sub(r'^  max_increment: \d+$', '  max_increment: 10')
    sub(r'^  time_controls:\n(?:  - \w+\n)+', '  time_controls:\n  - blitz\n  - rapid\n', flags=re.M)
    sub(r'^  challenge_initial_time:\n(?:  - \d+\n)+', '  challenge_initial_time:\n  - 180\n  - 300\n  - 600\n  - 900\n', flags=re.M)
    CFG.write_text(s, encoding='utf-8'); print('config updated; backup', list(BK.glob('config.yml.pre-gen13c0-*'))[0].name)
if __name__ == '__main__': main()
