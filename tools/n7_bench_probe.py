#!/usr/bin/env python3
"""UCI handshake and a depth-1 search for every benchmark engine (milliseconds of CPU); writes engines.json with id, options and SHA-256."""
import hashlib, json
from pathlib import Path
import chess, chess.engine
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); D = W / 'ext-engines/bench-20261222'
def find(sub, *pats):
    for p in pats:
        hit = sorted(x for x in (D / sub).rglob(p) if '__MACOSX' not in x.parts)
        if hit: return hit[0]
    return D / sub / 'missing'
ENGINES = {
    'stockfish-6': find('stockfish-6', '*bmi2.exe'), 'stockfish-7': find('stockfish-7', '*bmi2.exe'), 'stockfish-8': find('stockfish-8', '*bmi2.exe'),
    'stockfish-9': find('stockfish-9', '*bmi2.exe'), 'stockfish-10': W / 'stockfish10/stockfish10-x64-popcnt.exe', 'stockfish-11': find('stockfish-11', '*x64_bmi2.exe', '*x64_modern.exe', '*x64*.exe'),
    'stockfish-12': D / 'build/stockfish-12.exe', 'stockfish-15': D / 'build/stockfish-15.exe', 'stockfish-17': find('stockfish-17', 'stockfish*.exe'),
    'stockfish-19': W / 'stockfish/stockfish/stockfish-windows-x86-64-universal.exe',
    'ethereal-12.75': find('ethereal-12.75', '*.exe'), 'berserk-6': find('berserk-6', '*.exe'), 'rubichess-2.1': find('rubichess-2.1', '*BMI2*.exe', '*AVX2*.exe', '*.exe'),
    'obsidian-7.0': find('obsidian-7.0', '*.exe'), 'reckless-0.6.0': find('reckless-0.6.0', '*.exe'), 'plentychess-0.3.0': find('plentychess', '*.exe'),
    'alexandria-3.5': find('alexandria-3.5', '*.exe'), 'arasan-25.3': find('arasan', 'arasanx-64-avx2-bmi2.exe'),
    'koivisto-8.0': W / 'ext-engines/llm-repos/chess-engine-benchmark/chess-engine-benchmark-main/resources/engines/Koivisto_8.0-x64-windows-avx2.exe',
}
def main(only=None):
    out = D / 'engines.json'; R = json.loads(out.read_text()) if out.exists() else {}
    for name, exe in ENGINES.items():
        if only and name not in only: continue
        if not exe.exists(): R[name] = dict(ok=False, error='binary not present'); continue
        try:
            e = chess.engine.SimpleEngine.popen_uci(str(exe), cwd=str(exe.parent), timeout=20, creationflags=0x08000000)
            try:
                opts = {k: v for k, v in {'Hash': 64, 'Threads': 1, 'OwnBook': False}.items() if k in e.options}
                if 'Hash' not in e.options: raise ValueError('no Hash option')
                e.configure(opts); move = e.play(chess.Board(), chess.engine.Limit(depth=1)).move
                R[name] = dict(ok=move is not None, path=str(exe), id=e.id.get('name'), sha256=hashlib.sha256(exe.read_bytes()).hexdigest(),
                               ownbook='OwnBook' in e.options, limit_strength_default=str(e.options['UCI_LimitStrength'].default) if 'UCI_LimitStrength' in e.options else None)
            finally:
                e.quit()
        except Exception as x:
            R[name] = dict(ok=False, path=str(exe), error=f'{type(x).__name__}: {x}'[:300])
        out.write_text(json.dumps(R, indent=1))
    out.write_text(json.dumps(R, indent=1))
    for n, v in R.items(): print(n, 'OK' if v['ok'] else 'FAIL', v.get('id') or v.get('error'))
if __name__ == '__main__':
    import sys; main(sys.argv[1:] or None)
