#!/usr/bin/env python3
"""World championship benchmark report: only measured results and verified CCRL Blitz values (list computed 2026-12-22); writes
gen2-run/BENCHMARK-BERICHT.md and BENCHMARK-PARTIEN.pgn and returns the lines for the morning report."""
import io, json, math, statistics
from pathlib import Path
import chess, chess.pgn
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; Q = R / 'pipeline'

def read(p, d=''):
    try: return Path(p).read_text(encoding='utf-8', errors='replace')
    except OSError: return d
def elo(s): return -400 * math.log10(1 / s - 1)
def interval(g):
    """Elo difference with 95 % interval from the game scores; None where it is unbounded"""
    n = len(g); s = sum(g) / n
    if not 0 < s < 1: return f"{'über' if s >= 1 else 'unter'} jeder Schätzung (alle {'gewonnen' if s >= 1 else 'verloren'})"
    se = math.sqrt(sum((x - s) ** 2 for x in g) / n / n); lo, hi = max(s - 1.96 * se, 1e-3), min(s + 1.96 * se, 1 - 1e-3)
    return f'{elo(s):+.0f} [{elo(lo):+.0f}, {elo(hi):+.0f}]'
def fit(rows):
    N = sum(len(g) for _, g in rows); P = sum(sum(g) for _, g in rows)
    if not N or not 0 < P < N: return None
    lo, hi = 1500.0, 5000.0
    for _ in range(60):
        m = (lo + hi) / 2; e = sum(len(g) / (1 + 10 ** ((r - m) / 400)) for r, g in rows)
        lo, hi = (m, hi) if e < P else (lo, m)
    var = sum(sum((x - sum(g) / len(g)) ** 2 for x in g) for _, g in rows)
    slope = sum(len(g) * math.log(10) / 400 * (q := 1 / (1 + 10 ** ((r - lo) / 400))) * (1 - q) for r, g in rows)
    return lo, 1.96 * math.sqrt(var) / slope, N

def report():
    jobs = [json.loads(l) for l in read(Q / 'night.jsonl').splitlines() if l.strip()]
    ids = json.loads(read(W / 'ext-engines/bench-20261222/engines.json', '{}') or '{}')
    data = []
    for j in jobs:
        if not j['id'].startswith(('bench-', 'calib-quick-')): continue
        name = j['id'].replace('bench-', '').replace('calib-quick-', '')
        recs = [json.loads(x) for x in read(Q / j['id'] / 'tc.state.jsonl').splitlines() if x.startswith('{') and x.endswith('}')]
        g = [p for r in recs for p in r['game_points']]; forf = [w for r in recs for w in r.get('forfeits', [])]
        games = []
        for r in recs:
            for text in r.get('pgn', []):
                game = chess.pgn.read_game(io.StringIO(text))
                if game: games.append(game)
        length = statistics.mean(len(list(x.mainline_moves())) / 2 for x in games) if games else None
        st = json.loads(read(Q / j['id'] / 'status.json', '{}') or '{}')
        data.append(dict(name=name, rating=j.get('ccrl_blitz'), g=g, forf=forf, games=games, length=length, verdict=st.get('verdict'), version=ids.get(name, {}).get('id') or name, planned=2 * j['max_pairs']))
    out = ['', '# World Championship Benchmark (MAX-A2, Netz Mirror AVG3, 10+0.1, 1 Thread, 64 MB, ohne Ponder, ohne Tablebases)', '',
           'Interne Messung auf Ryzen 7 5700X, kein CCRL-Ergebnis. Unter 40 Partien je Gegner ist jede Einzelzahl eine kleine Stichprobe.', '',
           '| Gegner (gemeldete Version) | CCRL Blitz | Partien/geplant | S/R/N | Punkte | Elo-Differenz [95 %] | Ø Züge | Zeitüberschr. K/G | Stand |', '|---|---:|---:|---|---:|---|---:|---|---|']
    for d in data:
        g = d['g']
        out.append(f"| {d['version']} | {d['rating'] or 'nicht verifiziert'} | {len(g)}/{d['planned']} | {g.count(1)}/{g.count(0.5)}/{g.count(0)} | {100 * sum(g) / len(g):.0f} % | {interval(g)}{' (klein)' if len(g) < 40 else ''} | {d['length']:.0f} | {d['forf'].count('candidate')}/{d['forf'].count('baseline')} | {d['verdict'] or 'läuft/offen'} |" if g else
                   f"| {d['version']} | {d['rating'] or 'nicht verifiziert'} | 0/{d['planned']} | - | - | - | - | - | {d['verdict'] or 'noch nicht gespielt'} |")
    rated = [(d['rating'], d['g']) for d in data if d['rating'] and d['g']]; f = fit(rated)
    out += ['', '## Geschätzte Spielstärke', '']
    if f:
        perf = [r + elo(sum(g) / len(g)) for r, g in rated if 0 < sum(g) < len(g)]
        out += [f'- Gemeinsame Schätzung über alle Gegner mit verifiziertem Wert: **{f[0]:.0f}** ({f[2]} Partien)', f'- Statistisch (nur Stichprobe, 95 %): ±{f[1]:.0f}',
                f'- Systematisch, gemessen an der Streuung der Einzelleistungen je Gegner: Standardabweichung {statistics.pstdev(perf):.0f} Elo, Spanne {min(perf):.0f} bis {max(perf):.0f}' if len(perf) > 1 else '- Streuung je Gegner: noch nicht bestimmbar',
                '- Nicht quantifiziert: Fehler der CCRL-Werte (±7 bis ±19), andere Hardware und Zeitkontrolle (CCRL Blitz entspricht 2\'+1"), keine Tablebases.']
    else: out += ['Noch keine auswertbaren Partien.']
    sf = [d for d in data if d['name'].startswith('stockfish') and d['g']]
    out += ['', '## Stockfish-Generationen', '', ' → '.join(f"{d['name'].split('-')[1]}: {100 * sum(d['g']) / len(d['g']):.0f} % ({len(d['g'])})" for d in sorted(sf, key=lambda d: int(d['name'].split('-')[1]))) or 'noch keine']
    won = [d for d in data if 1 in d['g'] and d['rating']]; half = [d for d in data if d['g'] and sum(d['g']) / len(d['g']) >= 0.5 and d['rating']]
    best = lambda l: max(l, key=lambda d: d['rating'])
    out += ['', f"Stärkste Engine (verifizierter Wert) mit mindestens einem Sieg: {best(won)['version'] + ' (' + str(best(won)['rating']) + ')' if won else 'keine'}",
            f"Stärkste Engine mit mindestens 50 % der Punkte: {best(half)['version'] + ' (' + str(best(half)['rating']) + ', ' + str(len(best(half)['g'])) + ' Partien)' if half else 'keine'}"]
    s19 = next((d for d in data if d['name'] == 'stockfish-19'), None)
    out += [f"Stockfish 19: {len(s19['g'])} Partien, S/R/N {s19['g'].count(1)}/{s19['g'].count(0.5)}/{s19['g'].count(0)}" if s19 and s19['g'] else 'Stockfish 19: noch nicht gespielt']
    wins, losses = [], []
    for d in data:
        for game in d['games']:
            cw = game.headers.get('White') == 'candidate'; res = game.headers.get('Result'); game.headers['Event'] = f"Blackthink Benchmark vs {d['version']}"
            game.headers['White' if cw else 'Black'] = 'Blackthink MAX-A2'; game.headers['Black' if cw else 'White'] = d['version']
            if res == ('1-0' if cw else '0-1'): wins.append((-(d['rating'] or 0), len(list(game.mainline_moves())), str(game)))
            elif res == ('0-1' if cw else '1-0'): losses.append(((d['rating'] or 9999), len(list(game.mainline_moves())), str(game)))
    pick = sorted(wins)[:5] + sorted(losses)[:5]
    (R / 'BENCHMARK-PARTIEN.pgn').write_text('\n\n'.join(x[2] for x in pick) + '\n', encoding='utf-8')
    out += ['', 'Auswahl (Regel: Siege gegen die höchstbewerteten Gegner, Niederlagen gegen die niedrigstbewerteten, jeweils die kürzesten): BENCHMARK-PARTIEN.pgn', '',
            '## Schwächen und DataForge Ultra', '']
    total = sum(len(d['games']) for d in data); lost = end = 0
    for d in data:
        for game in d['games']:
            cw = game.headers.get('White') == 'Blackthink MAX-A2'
            if game.headers.get('Result') == ('0-1' if cw else '1-0'): lost += 1; end += len(game.end().board().piece_map()) <= 12
    out += [f'Beobachtet: {lost} Niederlagen in {total} Partien, davon {end} mit höchstens 12 Figuren am Ende.' if total else 'Noch keine Partien.',
            'Hypothesen (nicht belegt): Aus Endständen allein folgt keine Ursache; als Trainingsschwerpunkt erst nach Positionsanalyse der verlorenen Partien festlegen.']
    (R / 'BENCHMARK-BERICHT.md').write_text('\n'.join(out) + '\n', encoding='utf-8')
    return out

if __name__ == '__main__':
    import sys; sys.stdout.reconfigure(encoding='utf-8'); print('\n'.join(report()))
