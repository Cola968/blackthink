#!/usr/bin/env python3
"""Extra sections of the local morning report (owner 2026-12-22). Only reads result files; no interpretation beyond fixed rules."""
import csv, io, json, shutil, statistics, sys
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; Q = R / 'pipeline'; D = R / 'n7/night-prep'; DF = R / 'n7/dataforge'

def read(p, d=''):
    try: return Path(p).read_text(encoding='utf-8', errors='replace')
    except OSError: return d
def lines(p): return [l for l in read(p).splitlines() if l.strip()]

def games():
    out = ['', '## Gespielte Partien (aus den Zustandsdateien, Sicht des Kandidaten)', '', '| Auftrag | Partien | S | R | N | Zeitüberschreitungen K/B |', '|---|---:|---:|---:|---:|---|']
    for l in lines(Q / 'night.jsonl'):
        i = json.loads(l)['id']; recs = [json.loads(x) for x in lines(Q / i / 'tc.state.jsonl') if x.startswith('{') and x.endswith('}')]
        pts = [p for r in recs for p in r['game_points']]; f = [w for r in recs for w in r.get('forfeits', [])]
        out.append(f"| {i} | {len(pts)} | {pts.count(1)} | {pts.count(0.5)} | {pts.count(0)} | {f.count('candidate')}/{f.count('baseline')} |")
    return out

def pgn_diag():
    """heuristics from the PGNs only: they hold no depth, NPS or evaluation values"""
    import chess, chess.pgn
    val = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
    out = ['', '## Partie-Diagnostik (Beobachtungen aus PGN, Heuristik)', '',
           '| Auftrag | Partien | Niederlagen | davon <80 / 80-140 / >140 Halbzüge | Niederlagen mit Endstand ≤12 Figuren | Materialvorsprung ≥3 (8 Halbzüge) ohne Sieg |', '|---|---:|---:|---|---:|---:|']
    for l in lines(Q / 'night.jsonl'):
        i = json.loads(l)['id']; f = io.StringIO(read(Q / i / 'tc.pgn')); n = lo = end = lead = 0; b3 = [0, 0, 0]
        while (game := chess.pgn.read_game(f)) is not None:
            n += 1; cw = game.headers.get('White') == 'candidate'; res = game.headers.get('Result')
            won = res == ('1-0' if cw else '0-1'); lost = res == ('0-1' if cw else '1-0')
            board = game.board(); run = best = plies = 0
            for m in game.mainline_moves():
                board.push(m); plies += 1
                diff = sum(val[p.piece_type] * (1 if p.color == cw else -1) for p in board.piece_map().values())
                run = run + 1 if diff >= 3 else 0; best = max(best, run)
            if lost:
                lo += 1; b3[0 if plies < 80 else 1 if plies <= 140 else 2] += 1; end += len(board.piece_map()) <= 12
            lead += best >= 8 and not won
        if n: out.append(f'| {i} | {n} | {lo} | {b3[0]} / {b3[1]} / {b3[2]} | {end} | {lead} |')
    return out + ['', 'Nicht ableitbar, weil nicht protokolliert: Suchtiefe, NPS je Zug, Zeitverbrauch je Zug, Bewertungssprünge. Ursachen für Niederlagen sind damit offen.']

def dataforge():
    out = ['', '## DataForge A und B (900 MHz, 100 W)', '', '| Arm | Epochen | bester Val-Verlust (Epoche) | finaler Val-Verlust | Steps/s (Median) | Temp max | Lüfter max | Export |', '|---|---:|---|---:|---:|---:|---:|---|']
    rows = list(csv.DictReader(io.StringIO(read(R / 'n7/silent-test/samples.csv'))))
    for a in 'AB':
        v = [x for x in (json.loads(l) for l in lines(DF / f'train-{a}/metrics.jsonl')) if 'val_loss' in x]; s = [r for r in rows if r['run'] == f'train-{a}']
        if not v or not s: out.append(f'| {a} | keine Daten | | | | | | |'); continue
        b = min(v, key=lambda x: x['val_loss']); rate = [float(r['steps_per_s']) for r in s if r['steps_per_s']]
        out.append(f"| {a} | {len(v)} | {b['val_loss']:.6f} ({b['epoch']}) | {v[-1]['val_loss']:.6f} | {statistics.median(rate) if rate else 0:.1f} | {max(float(r['temp_c']) for r in s):.0f} | {max(float(r['fan_pct']) for r in s):.0f} % | {'ja' if (DF / f'{a}.bnn').exists() else 'nein'} |")
    return out + ['', 'Die Val-Verluste von A und B stammen aus verschiedenen Validierungssätzen (je Arm) und sind nicht direkt vergleichbar.',
                  'Vergleich 900 gegen 750 MHz: nicht zuverlässig trennbar (der SM-Takt wurde in früheren Läufen nicht mitprotokolliert, Netzbreite und Datensatz unterscheiden sich).']

def night_accounting():
    import datetime as dt
    D2 = R / 'n7/night-monitor'; rows = [l.split(',') for l in lines(D2 / 'activity.csv')]
    out = ['', '## Nachtzeit, Leerlauf, Wiederherstellung', '']
    if rows:
        ts = [dt.datetime.fromisoformat(r[0]) for r in rows]; night = [(t, r) for t, r in zip(ts, rows) if t.hour >= 22 or (t.hour, t.minute) < (9, 15)]
        n = len(night); prod = sum(r[1] == 'productive' for _, r in night); longest = run = 0; causes = {}
        for _, r in night:
            run = run + 1 if r[1] == 'idle' else 0; longest = max(longest, run)
            if r[1] == 'idle': causes[r[2]] = causes.get(r[2], 0) + 1
        if n: out += [f'Gemessen ab {night[0][0]:%H:%M} bis {night[-1][0]:%H:%M} (Nachtbetrieb ab 22:51; davor nicht gemessen): {n} Minutenproben, produktiv {prod} ({100 * prod / n:.1f} %), Leerlauf {n - prod} min, längster Leerlauf {longest} min.',
                      'Ursachen im Leerlauf (Minuten): ' + (', '.join(f'{k}: {v}' for k, v in causes.items()) or 'keine')]
    st = json.loads(read(D2 / 'state.json', '{}') or '{}')
    out += [f"Stillstände beendet: {st.get('stalls', 0)} | Engine-Fehler: {st.get('faults', 0)} | Neustarts Nachtläufer: {min(st.get('runner_restarts', 0), 3)} | Neustarts Monitor: {read(D2 / 'watchdog.count', '0')} | Fehlversuche je Auftrag: {st.get('failures', {})}",
            f"Blockiert: {st.get('blocked', {}) or 'keine'} | CPU-Regelverstöße (korrigiert): {st.get('violations', 0)}"]
    res = [l.split(',') for l in lines(R / 'resources.csv')[1:]]; res = [r for r in res if len(r) > 8 and r[0] >= '2026-12-22 22:53']
    if res: out += [f"GPU seit 22:53 (30-s-Proben): max {max(float(r[6]) for r in res):.0f} °C, max {max(float(r[7]) for r in res):.0f} W, Limit {res[-1][8]} W, Proben mit GPU-Training-Lease: {sum('df' in r[-1] or 'pilot' in r[-1] for r in res)}. Die Auslastung stammt auch vom Desktop."]
    out += ['', '### Restaufwand', '', '| offener Auftrag | Paare fertig / Maximum | gemessene Sekunden je Paar | höchstens noch |', '|---|---|---:|---:|']
    for l in lines(Q / 'night.jsonl'):
        j = json.loads(l); i = j['id']
        if (Q / i / 'status.json').exists(): continue
        n = len(lines(Q / i / 'tc.state.jsonl')); secs = None
        a = [r for r in rows if len(r) > 4 and r[3] == i and r[1] == 'productive']
        if len(a) > 1 and int(a[-1][4]) > int(a[0][4]): secs = 60 * len(a) / (int(a[-1][4]) - int(a[0][4]))
        out.append(f"| {i} | {n} / {j['max_pairs']} | {f'{secs:.0f}' if secs else 'nicht gemessen'} | {f'{(j[chr(109) + chr(97) + chr(120) + chr(95) + chr(112) + chr(97) + chr(105) + chr(114) + chr(115)] - n) * secs / 3600:.1f} h' if secs else '?'} |")
    out += ['', '### Ereignisse', '', '```'] + [l[:220] for l in lines(D2 / 'events.log')[-20:]] + ['```']
    return out

def incidents():
    out = ['', '## Vorfälle und Einschränkungen', '',
           '1. MAX-A2 30+0.3: Die Eröffnungspaare mit idx 2 und 3 (4 Partien) liefen zwischen 22:51 und 22:55 Uhr gleichzeitig mit den CPU-Exporten auf denselben vier Kernen (Sperre griff nicht). Sie sind NICHT entfernt worden.']
    recs = [json.loads(x) for x in lines(Q / 'max-a2-vs-champion-30p0.3/tc.state.jsonl') if x.startswith('{') and x.endswith('}')]
    for name, rr in (('alle Paare', recs), ('ohne idx 2 und 3', [r for r in recs if r['idx'] not in (2, 3)])):
        p = [x for r in rr for x in r['game_points']]
        if p: out.append(f'   - {name}: {len(p)} Partien, S/R/N {p.count(1)}/{p.count(0.5)}/{p.count(0)}, Punkte {100 * sum(p) / len(p):.1f} %')
    out += ['2. Die erste NPS-Messung (22:55) lief neben Partien und ist ungültig (verworfen als nps-invalid.json). Eine neue läuft erst nach Abschluss der Warteschlange.',
            '3. Erster GPU-Sicherheitstest FEHLGESCHLAGEN, Ursache: (a) die Schwelle der ausgelösten Pause lag 1 °C über dem Stand bei laufendem Training B, die Temperatur stieg nicht; (b) der Test bekam trotz laufendem B eine GPU-Freigabe. Wahrscheinliche Ursache (nicht nachgestellt): eine Sperrdatei war während des Ersetzens unlesbar und zählte als frei. Behoben (Wiederholung, unlesbar = belegt), Belastungstest ohne Aussetzer; zweiter Sicherheitstest bestanden.']
    return out

def early_stopping():
    out = ['', '## Early Stopping (Rechnung aus vorhandenen Verläufen, Geduld 3 Epochen)', '', '| Lauf | Epochen | beste Epoche | Ende bei Geduld 3 | gesparte Trainingszeit |', '|---|---:|---:|---:|---:|']
    for name, d in (('DataForge A', DF / 'train-A'), ('DataForge B', DF / 'train-B'), ('H768 v2', R / 'n7/h768v2/h768')):
        v = [x for x in (json.loads(l) for l in lines(d / 'metrics.jsonl')) if 'val_loss' in x]
        if not v: continue
        best, stop = v[0], len(v)
        for x in v:
            if x['val_loss'] < best['val_loss'] * 0.999: best = x
            elif x['epoch'] - best['epoch'] >= 3: stop = x['epoch']; break
        true = min(v, key=lambda x: x['val_loss'])
        out.append(f"| {name} | {len(v)} | {true['epoch']} | {stop} | {100 * (1 - stop / len(v)):.0f} % |")
    return out + ['', 'Val-Verlust ist kein Spielstärkebeleg; ob das beste Netz besser spielt, zeigen die Vergleiche bestes gegen finales Netz.']

def quick_calib():
    import math
    rows = []
    for l in lines(Q / 'night.jsonl'):
        j = json.loads(l)
        if not j['id'].startswith('calib-quick-'): continue
        g = [p for x in lines(Q / j['id'] / 'tc.state.jsonl') if x.startswith('{') and x.endswith('}') for p in json.loads(x)['game_points']]
        rows.append((j['id'][12:], j['ccrl_blitz'], g))
    out = ['', '## Externer Schnelltest MAX-A2 (10+0.1, intern, kein CCRL-Ergebnis)', '', '| Gegner | CCRL-Blitz 22.12.2026 | Partien | S/R/N | Punkte |', '|---|---:|---:|---|---:|']
    for n, r, g in rows: out.append(f"| {n} | {r} | {len(g)} | {g.count(1)}/{g.count(0.5)}/{g.count(0)} | {100 * sum(g) / len(g):.1f} % |" if g else f'| {n} | {r} | 0 | | |')
    N = sum(len(g) for *_, g in rows); P = sum(sum(g) for *_, g in rows)
    if not N or P <= 0 or P >= N: return out
    lo, hi = 2000.0, 4500.0
    for _ in range(60):
        m = (lo + hi) / 2; e = sum(len(g) / (1 + 10 ** ((r - m) / 400)) for _, r, g in rows)
        lo, hi = (m, hi) if e < P else (lo, m)
    var = sum(sum((x - sum(g) / len(g)) ** 2 for x in g) for *_, g in rows if g)
    slope = sum(len(g) * math.log(10) / 400 * (q := 1 / (1 + 10 ** ((r - lo) / 400))) * (1 - q) for _, r, g in rows)
    return out + ['', f'Gemeinsame Schätzung: {lo:.0f}, 95 % nur Stichprobe ±{1.96 * math.sqrt(var) / slope:.0f} ({N} Partien). Ohne Fehler der Referenzwerte und ohne Unterschied zu CCRL-Hardware und -Zeitkontrolle (2\'+1\").']

def report():
    n = json.loads(read(D / 'nps.json', '{}') or '{}')
    out = games()
    try:
        import n7_bench_report; out += n7_bench_report.report()
    except Exception as e: out += ['', f'Benchmark-Auswertung fehlgeschlagen: {e!r}']
    out += ['', '## Geschwindigkeit H768 v2', '', f"NPS H512 {n.get('h512')}, H768 v2 {n.get('h768v2')}, Unterschied {n.get('h768v2_vs_h512_pct')} % (gleiche Engine, 1 Thread, 16 Stellungen)." if n else 'keine Messung']
    out += dataforge()
    for f in (night_accounting, incidents, early_stopping):
        try: out += f()
        except Exception as e: out += ['', f'Abschnitt {f.__name__} fehlgeschlagen: {e!r}']
    try: out += pgn_diag()
    except Exception as e: out += ['', f'Partie-Diagnostik fehlgeschlagen: {e!r}']
    T = R / 'n7/testset'; blocks = list((T / 'games').rglob('*.btd')) if (T / 'games').exists() else []
    out += ['', '## Unabhängiger Testsatz', '', f"Partie-Erzeugung abgeschlossen: {(T / 'games-done').exists()} | Datendateien: {len(blocks)}, {sum(p.stat().st_size for p in blocks) // 32} Datensätze | Auswahl und Überschneidungsprüfung: noch nicht ausgeführt.",
            'Partie-Kennung: Bytes 28-31 jedes Datensatzes sind ein game_index (eindeutig nur je Kampagne/Seed). Korrektur: eine frühere Aussage, es gebe keine Partie-IDs, war falsch.']
    out += ['', read(D / 'calib-prep.md', '## Externe Kalibrierung\n\nPrüfung fehlt.')]
    out += ['', '## Fünf-Tage-Autonomie', '', 'Nicht aktiviert (deine Abnahme steht aus). Warteschlange: gen2-run/autopilot/queue.pending.jsonl.',
            f"GPU-Sperre aktiv: {(R / 'auto/GPU_SAFETY_PAUSE.json').exists()} {read(R / 'auto/GPU_SAFETY_PAUSE.json')[:300]}"]
    cpu = [float(l.split(',')[1]) for l in lines(D / 'cpu.csv')]
    out += ['', '## CPU, Speicher', '', (f'CPU-Gesamtauslastung des PCs: Mittel {statistics.mean(cpu):.0f} %, Maximum {max(cpu):.0f} % (16 logische Kerne; 4 entsprechen 25 %, inklusive fremder Programme).' if cpu else 'keine CPU-Messung'),
            f'CPU-Temperatur: ohne Administratorwerkzeuge nicht zuverlässig auslesbar. SSD frei: {shutil.disk_usage(str(R)).free / 2**30:.0f} GB.']
    out += ['', '## Protokolle (Wächter, Nachtvorbereitung)', '', '```'] + [x[:220] for x in lines(R / 'n7/gpu-guard/guard.log')[-10:] + lines(D / 'run.log')[-22:]] + ['```']
    return out + ['', read(D / 'PLAN.md')]

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); print('\n'.join(report()))
