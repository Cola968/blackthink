#!/usr/bin/env python3
"""Night keeper (owner 2026-12-22): restarts the night runner if it dies (at most 3 times, only when no match process is left) and writes
MORGENBERICHT-lokal.md at 08:45 from the result files - without Claude. Quiet: one cheap process check every 2 min."""
import ctypes, datetime as dt, json, os, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n7_pipeline as pl
W, R, Q = pl.W, pl.R, pl.Q; NOWIN = 0x08000000
def L(m): open(Q / 'keeper.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def read(p, d=''):
    try: return p.read_text(encoding='utf-8', errors='replace')
    except OSError: return d
def report(name='MORGENBERICHT-lokal.md'):
    out = [f"# Morgenbericht (lokal erzeugt, ohne Deutung) {time.strftime('%F %T')}", '', '## Nachtwarteschlange', '', '| Auftrag | Stand | Ergebniszeile (W/D/L, Elo, 95-%-KI, Forfeits) |', '|---|---|---|']
    for l in read(Q / 'night.jsonl').splitlines():
        if not l.strip(): continue
        j = json.loads(l); d = Q / j['id']; s = json.loads(read(d / 'status.json', '{}') or '{}')
        last = [x for x in read(d / 'tc.log').splitlines() if x.startswith(('pairs', 'final:'))]
        said = [x for x in read(d / 'tc.log').splitlines() if x.startswith('verdict:')]
        if said and s.get('verdict') == 'undecided': s['verdict'] = said[-1][9:].split('   ')[0]   # older runner: decision only in the log
        out.append(f"| {j['id']} | {s.get('verdict', 'offen (Zwischenstand gesichert)' if last else 'nicht begonnen')} | {s.get('line') or (last[-1] if last else '')} |")
    v = R / 'n7/h768v2'; out += ['', '## H768 v2', '', f"Training abgeschlossen: {(v / 'TRAINED').exists()} | Gate fehlgeschlagen: {(v / 'GATE_FAILED').exists()}", '', '```'] + [x[:400] for x in read(v / 'run.log').splitlines() if 'pretest' not in x][-25:] + ['```']
    rows = [x.split(',') for x in read(R / 'resources.csv').splitlines()[1:] if x[:10] >= time.strftime('%F', time.localtime(time.time() - 14 * 3600))]
    if rows:
        f = lambda i: [float(r[i]) for r in rows if len(r) > i and r[i].replace('.', '', 1).isdigit()]
        out += ['', '## Ressourcen (letzte Aufzeichnungen)', '', f"RAM frei min {min(f(1)):.1f} GB | zugesichert max {max(f(2)):.1f} GB | Platte frei min {min(f(4)):.0f} GB | VRAM max {max(f(5)):.0f} MiB | GPU max {max(f(6)):.0f} C"]
    out += ['', '## Probleme (Protokolle)', '', '```'] + [x[:250] for x in (read(Q / 'keeper.log') + '\n' + read(Q / 'pipeline.log')).splitlines() if any(k in x for k in ('attempt', 'skipped', 'restart', 'waiting', 'ERROR'))][-12:] + ['```']
    out += audit_section()
    try:
        import n7_night_extra; out += n7_night_extra.report()
    except Exception as e: out += ['', f'Zusatzabschnitte fehlgeschlagen: {e!r}']
    out += ['', read(R / 'n7/dataforge/PLAN.md'), '', '## Autonomie', '', 'Warteschlange vorbereitet (autopilot/queue.pending.jsonl, nicht aktiv). Aktivierung: Prüfungen, queue.pending -> queue.jsonl, AWAY_24H, n7_autopilot starten.']
    (W / 'gen2-run' / name).write_text('\n'.join(out) + '\n', encoding='utf-8')
def audit_section():
    """data audit results with rule-based (not interpretive) recommendations"""
    D = R / 'n7/data-audit'; out = ['', '## Datenaudit (nur lesend)', '']
    pools = sorted(D.glob('pool-*.json'))
    if not pools: return out + ['noch keine Ergebnisse']
    out += ['| Pool | Trainingsstellungen | Duplikate | Nachbarn derselben Partie | Val auch im Training | je Partie |', '|---|---:|---:|---:|---:|---:|']
    for f in pools:
        d = json.loads(read(f)); tr = [s for s in d['files'].values() if s['split'] == 'train']; n = sum(s['rows'] for s in tr)
        out.append(f"| {d['pack']} | {n:,} | {100 * d['train_total']['duplicate_share']:.2f} % | {100 * sum(s['neighbours_related_share'] * s['rows'] for s in tr) / n:.1f} % | {', '.join(f'{100 * v:.2f} %' for v in d['validation_rows_also_in_train'].values())} | {sum(s['estimated_samples_per_game'] * s['rows'] for s in tr) / n:.0f} |")
    h = json.loads(read(D / 'overfit-history.json', '{}') or '{}')
    if h:
        out += ['', f"Overfitting-Rückblick: {len(h)} Läufe, {sum(v['worsening_pct'] > 0.5 for v in h.values())} mit mehr als 0,5 % Verschlechterung nach der besten Epoche, {sum(v['worsening_pct'] > 2 for v in h.values())} mit mehr als 2 %."]
    out += ['', 'Offen: Testsatz aus neu erzeugten Partien, Val-Verlust gegen Elo, Stellungsklassen (taktisch/schwer), Vergleich Datenmenge/Labels/Rezept (GPU, nur mit Freigabe), externe Kalibrierung, Autonomie-Warteschlange.',
            '', 'Ableitbar (Regeln, keine Elo-Belege): Duplikate unter 1 % sind kein Engpass; sehr verwandte Nachbarstellungen sprechen dafür, weniger Stellungen je Partie und mehr Partien als Trainingsarm zu vergleichen; Verschlechterung nach der besten Epoche spricht für Early Stopping bzw. Auswahl der besten Epoche, mit Spielnachweis.']
    return out
def main():
    lock = Q / 'keeper.pid'
    try:
        old = int(lock.read_text())
        if old != os.getpid() and pl.pid_runs(old): return 0
    except (OSError, ValueError): pass
    lock.write_text(str(os.getpid())); L('keeper started'); restarts = 0; reported = None; second = None; cpu = pl.cpu_times()
    while not (Q / 'STOP').exists():
        now = dt.datetime.now(); t = now.time()
        if t >= dt.time(22, 20) or t < dt.time(8, 30):
            try: alive = pl.pid_runs(int((Q / 'night.pid').read_text()))
            except (OSError, ValueError): alive = False
            if not alive and pl.night_pick(pl.jl(Q / 'night.jsonl')):
                left = pl.ps("@(Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Where-Object { $_.CommandLine -match 'sprt\\.py' }).Count")
                if left == '0' and restarts < 3:
                    restarts += 1; L(f'night runner not alive: restart {restarts} of 3'); subprocess.Popen([str(W / 'pytorch-v05-cu132/Scripts/pythonw.exe'), str(W / 'bt-nr/tools/n7_pipeline.py'), 'night'], cwd=str(W), creationflags=NOWIN)
        if dt.time(8, 45) <= t < dt.time(9, 30) and reported != now.date(): report(); reported = now.date(); L('morning report written')
        if dt.time(9, 0) <= t < dt.time(9, 40) and second != now.date(): report('STATUS-0900.md'); second = now.date(); L('09:00 status written')
        now_cpu = pl.cpu_times(); d = max(now_cpu[1] - cpu[1], 1)
        with open(R / 'n7/night-prep/cpu.csv', 'a') as f: f.write(f"{time.strftime('%F %T')},{100 * (1 - (now_cpu[0] - cpu[0]) / d):.0f}\n")
        cpu = now_cpu; time.sleep(120)
    return 0
if __name__ == '__main__':
    if '--report' in sys.argv: report()
    else: sys.exit(main())
