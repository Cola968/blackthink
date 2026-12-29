#!/usr/bin/env python3
"""One fastchess match A vs B, resumable, colour-paired; writes a line to results.jsonl.
usage: match.py name A.json B.json [--tc 8+0.08 | --nodes N] [--games N] [--conc N] [--sprt lo hi] [--seed N] [--book file]
A.json: {"exe": path, "net": path, "opts": {..}}. The engines are checked before the start (network really loaded, bench-free)."""
import argparse, hashlib, json, re, subprocess, sys, threading, time
from pathlib import Path
C = Path(__file__).resolve().parent; W = C.parents[3]; FC = W / 'fastchess/fastchess-windows-x86-64/fastchess.exe'
ap = argparse.ArgumentParser(); a = ap.add_argument
a('name'); a('A'); a('B'); a('--tc'); a('--nodes', type=int); a('--games', type=int, default=3000); a('--conc', type=int, default=14); a('--sprt', type=float, nargs=2)
a('--seed', type=int, default=1); a('--book', default=str(W / 'books/UHO_Lichess_4852_v1.epd')); a('--hash', type=int, default=64); a('--no-adj', action='store_true')   # play to the real end: no resign and no draw rule
o = ap.parse_args(); D = C / 'matches' / o.name; D.mkdir(parents=True, exist_ok=True)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
E = [json.loads(Path(x).read_text()) for x in (o.A, o.B)]
for e in E:
    t = 'uci\n' + (f'setoption name EvalFile value {e["net"]}\n' if e['net'] else '') + ''.join(f'setoption name {k} value {v}\n' for k, v in e.get('opts', {}).items()) + 'isready\nposition startpos\ngo depth 6\n'
    p = subprocess.Popen([e['exe']], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, creationflags=0x08000000); p.stdin.write(t); p.stdin.flush(); out = []
    for l in p.stdout:
        out.append(l)
        if l.startswith('bestmove'): break
    p.stdin.write('quit\n'); p.stdin.flush(); p.wait(10); s = ''.join(out)
    names = set(re.findall(r'option name (.+?) type', s)); miss = [k for k in e.get('opts', {}) if k not in names]
    if (e['net'] and 'EvalFile loaded' not in s) or miss: sys.exit(f'INVALID engine {e}: loaded={"EvalFile loaded" in s} missing options={miss}')
cfg = D / 'config.json'; meta = dict(name=o.name, A=E[0], B=E[1], sha=[[sha(e['exe']), sha(e['net']) if e['net'] else None] for e in E], tc=o.tc, nodes=o.nodes, games=o.games, sprt=o.sprt, seed=o.seed, conc=o.conc, book=o.book, hash=o.hash, no_adj=o.no_adj)
(D / 'meta.json').write_text(json.dumps(meta, indent=1))
if cfg.exists(): cmd = [str(FC), '-config', f'file={cfg}', f'outname={cfg}', 'stats=true']; print('RESUME', flush=True)
else:
    cmd = [str(FC)]
    for n, e in zip('AB', E): cmd += ['-engine', f'cmd={e["exe"]}', f'name={n}'] + ([f'option.EvalFile={e["net"]}'] if e['net'] else []) + [f'option.{k}={v}' for k, v in e.get('opts', {}).items()]
    cmd += ['-each', 'proto=uci', f'option.Hash={o.hash}', 'option.Threads=1'] + ([f'tc={o.tc}', 'timemargin=20'] if o.tc else ['tc=inf', f'nodes={o.nodes}'])
    cmd += ['-openings', f'file={o.book}', 'format=' + ('epd' if o.book.endswith('epd') else 'pgn'), 'order=random', '-srand', str(o.seed), '-games', '2', '-rounds', str(o.games // 2), '-repeat', '-recover',
            '-concurrency', str(o.conc), *([] if o.no_adj else ['-draw', 'movenumber=34', 'movecount=8', 'score=8', '-resign', 'movecount=3', 'score=600', 'twosided=true']),
            '-ratinginterval', '100', '-scoreinterval', '1000', '-report', 'penta=true', '-pgnout', f'file={D / "games.pgn"}', 'notation=uci', 'nodes=true', 'seldepth=false', '-config', f'outname={cfg}', '-autosaveinterval', '20']
    if o.sprt: cmd += ['-sprt', f'elo0={o.sprt[0]}', f'elo1={o.sprt[1]}', 'alpha=0.05', 'beta=0.05', 'model=logistic']
t0 = time.time(); last = {}
with open(D / 'out.log', 'a', encoding='utf-8') as f:
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=D, encoding='utf-8', errors='replace', creationflags=0x08000000)
    for l in p.stdout:
        if l.startswith(('Warning;', 'Info;', 'Position;', 'Moves;', 'Line;')): continue
        if l.startswith(('Started game', 'Finished game')) :
            if 'forfeit' not in l and 'loses on time' not in l and 'disconnect' not in l and 'illegal' not in l: continue
        f.write(l); f.flush()
        if (l.startswith('SPRT') and 'completed' in l) or l.startswith('Finished match'):   # seen 29.12.: fastchess hung after its final report
            threading.Timer(30, lambda: p.poll() is None and subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True)).start()
        for k in ('Elo:', 'Games:', 'Ptnml', 'LLR:', 'nElo'):
            if l.startswith(k): last[k] = l.strip()
        if 'Elo:' in l and 'nElo' in l: last['Elo:'] = l.strip()
txt = (D / 'out.log').read_text(encoding='utf-8')
r = dict(time=time.strftime('%F %T'), name=o.name, rc=p.wait(), min=round((time.time() - t0) / 60, 1), forfeits=txt.count('loses on time'), disconnects=txt.count('disconnect'), **last)
open(C / 'results.jsonl', 'a').write(json.dumps(r) + '\n'); print(json.dumps(r))
