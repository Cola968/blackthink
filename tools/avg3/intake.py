#!/usr/bin/env python3
"""Intake of the AVG3 files when the owner's PC is back: check identity, copy to a new backup folder, UCI smoke.
usage: python intake.py GEN2_RUN_DIR BACKUP_DIR [--engine blackthink.exe]
Read-only on the source. BACKUP_DIR must not exist yet. Exit code 0 only if every present file matches and the two
required files are there. Hashes: docs/V0.7/A3-H512-HANDOVER-2026-12-22.md. Standard library only."""
import argparse, hashlib, json, shutil, subprocess, sys, threading
from pathlib import Path

RUN = 'h512-n7a-g14m'
FILES = {  # relative to GEN2_RUN_DIR: (sha256, required)
    'n7/h512-n7a-g14m-avg3.bnn': ('49aef5912e8801ee738cb8a99f809ff11500dcd597244f4df16d8ccd036cdd22', True),
    f'{RUN}/avg3.pt': ('6848393f71e8fb7eb8db2d39cce7796a29751ea42fa979f5eff3a4535bd03e1f', True),
    f'{RUN}/epoch-18.pt': ('eaf0cba694783cc6490d50f18626ea8cf2e7e6ceafb82638d37b55cf203e27be', False),
    f'{RUN}/epoch-19.pt': ('c0334cbdfd048196ca005ef1918b47f03f7c986cc61f570c4c3f98437b2a5f82', False),
    f'{RUN}/epoch-20.pt': ('a34e88d08ea5b1f4d74d00452f8a4d6c351a65549c1379c1248e443201c5b4a0', False),
    f'{RUN}/config.json': ('c79add67d3c59d5c4d24db65d21de269042dbcca916d59de919aa32a37dece5e', False),
    'champions/h512-a13c0-best.pt': ('6cfa3b28c4d1167dc369c69d3e2463961f4dca7822e75a1448392fd546546f80', False),
}


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def smoke(engine, net, timeout=60):
    """One wall-clock deadline for the whole session; the engine is killed and reaped on expiry."""
    cmds = f'uci\nsetoption name EvalFile value {net}\nisready\nposition startpos\neval\ngo nodes 2000\n'
    p = subprocess.Popen([str(engine)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    lines, done = [], threading.Event()

    def read():
        for line in p.stdout:
            lines.append(line.rstrip())
            if line.startswith('bestmove'):
                break
        done.set()

    reader = threading.Thread(target=read, daemon=True)
    try:
        p.stdin.write(cmds); p.stdin.flush()
        reader.start()
        timed_out = not done.wait(timeout)
        if not timed_out:
            p.stdin.write('quit\n'); p.stdin.close()
            p.wait(timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        timed_out = True
    finally:
        if p.poll() is None:
            p.kill()
        p.wait()
    seen = list(lines)
    loaded = any(x.startswith('info string EvalFile loaded') for x in seen)
    ev = [x for x in seen if x.startswith('info string eval ')]
    ok = (not timed_out and loaded and bool(ev) and 'NNUE' in ev[0]
          and any(x.startswith('bestmove') for x in seen))
    return ok, {'eval': ev[:1], 'loaded': loaded, 'timeout': timed_out}


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('source', type=Path); a.add_argument('backup', type=Path); a.add_argument('--engine', type=Path)
    a = a.parse_args()
    if a.backup.exists():
        sys.exit(f'{a.backup} exists already; choose a new folder (nothing is overwritten)')
    report, ok = {}, True
    for rel, (want, required) in FILES.items():
        src = a.source / rel
        if not src.is_file():
            report[rel] = 'MISSING' if required else 'absent'
            ok &= not required
            continue
        got = sha(src)
        if got != want:
            report[rel] = f'HASH MISMATCH {got}'; ok = False
            continue
        dst = a.backup / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        report[rel] = 'ok, copied' if sha(dst) == want else 'COPY CORRUPT'
        ok &= report[rel] == 'ok, copied'
    net = a.backup / 'n7/h512-n7a-g14m-avg3.bnn'
    if a.engine and net.is_file():
        passed, info = smoke(a.engine, net.resolve())
        report['uci'] = {'pass': passed, **info, 'engine_sha256': sha(a.engine)}
        ok &= passed
    a.backup.mkdir(parents=True, exist_ok=True)
    (a.backup / 'intake-receipt.json').write_text(json.dumps({'pass': ok, 'files': report}, indent=1) + '\n')
    print(json.dumps({'pass': ok, 'files': report}, indent=1))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
