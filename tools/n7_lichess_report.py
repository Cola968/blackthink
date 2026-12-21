#!/usr/bin/env python3
"""Lichess game log (read-only on PGNs): copies new PGNs to gen2-run/lichess/archive/ and appends one JSON line per game to gen2-run/lichess/games.jsonl:
game id, date/time, opponent, ratings, colour, result, time control, termination, engine version + binary sha + net sha (from the PGN headers written by the bot), loss class.
Loss class (only for lost games): 'time' (Termination Time forfeit / our clock), 'technical' (abandoned/disconnect/no-start/illegal/engine error terminations, or missing result), 'chess' (all other: mate/resign/adjudication)."""
import json, re, shutil
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); P = W / 'blackthink-publish/lichess/pgn'; A = W / 'gen2-run/lichess/archive'; J = W / 'gen2-run/lichess/games.jsonl'
A.mkdir(parents=True, exist_ok=True); done = set()
if J.exists(): done = {json.loads(l)['id'] for l in J.read_text(encoding='utf-8').splitlines() if l.strip()}
n = 0
for f in sorted(P.glob('*.pgn')):
    t = f.read_text(encoding='utf-8', errors='replace'); h = dict(re.findall(r'^\[(\w+) "(.*)"\]', t, re.M)); gid = h.get('GameId') or f.stem
    if gid in done or 'Result' not in h: continue
    if not (A / f.name).exists(): shutil.copy2(f, A / f.name)
    me_white = h.get('White') == 'Blackthink'; res = h['Result']; score = {'1-0': 1, '0-1': 0, '1/2-1/2': .5}.get(res)
    mine = None if score is None else (score if me_white else 1 - score)
    term = h.get('Termination', ''); cls = ''
    if mine is None: cls = 'technical'
    elif mine == 0: cls = 'time' if re.search('time', term, re.I) else 'technical' if re.search('abandon|disconnect|error|illegal|unterminated', term, re.I) else 'chess'
    row = dict(id=gid, utc=h.get('UTCDate', '') + ' ' + h.get('UTCTime', ''), opponent=h.get('Black' if me_white else 'White'), opp_elo=h.get('BlackElo' if me_white else 'WhiteElo'), own_elo=h.get('WhiteElo' if me_white else 'BlackElo'),
               colour='white' if me_white else 'black', result=res, own_score=mine, tc=h.get('TimeControl'), event=h.get('Event'), termination=term, version=h.get('BlackthinkVersion'), binary_sha=h.get('BlackthinkBinarySHA256'), net_sha=h.get('BlackthinkNNUESHA256'), loss_class=cls)
    J.open('a', encoding='utf-8').write(json.dumps(row, ensure_ascii=False) + '\n'); n += 1
print(n, 'new games logged')
