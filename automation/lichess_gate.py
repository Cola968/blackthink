#!/usr/bin/env python3
"""Conditional Lichess re-activation of the paused Blackthink bot (owner mandate 2026-12-14).

Modes:  gate     - print which acceptance conditions are still missing (no side effects)
        run      - wait for Codex' acceptance file, then activate and monitor 30 games (auto-pause on severe problems)
Nothing happens unless ALL conditions in the acceptance file hold. Bot stays paused on failed/inconclusive/missing acceptance.
The token is never read or printed here; start-blackthink.ps1 loads it itself (DPAPI/local file) as before.

Acceptance file written by Codex (schema 1): blackthink-publish/_n51-live-package-prep/N6-ACCEPTANCE.json
  candidate_net_sha256, engine_path, engine_sha256, uci_options{...},
  parity_pass, blunder_504_25k (int), blunder_504_12ms (int), holdout_no_regression,
  sprt{verdict:"H1"|"H0"|"inconclusive", baseline:"N5.1", pairs}, cpu_release_confirmed, activation_approved, accepted_by:"codex"
"""
import argparse, copy, hashlib, json, re, subprocess, sys, time
from pathlib import Path

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work')
PUB = W / 'blackthink-publish'; LI = PUB / 'lichess'; PREP = PUB / '_n51-live-package-prep'
ACC = PREP / 'N6-ACCEPTANCE.json'; HAND = PREP / 'N6-25M-HANDOFF.json'
BOTCFG = W / 'lichess-bot' / 'config.yml'; PGN = LI / 'pgn'; LOGS = LI / 'logs'
REPO = W / 'bt-n51'; DOC = REPO / 'docs' / 'V0.5' / 'N6-LICHESS-ACTIVATION.md'
NAME = 'blackthink'
BUSY = re.compile(r'(?i)sprt(_replay)?\.py|fastchess|stockfish\.exe|candidate\.exe|bt_selfplay|nnue_train|nnue_export|lichess-bot\.py|supervise_bot\.py')

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()

def procs():
    o = subprocess.run(['powershell', '-NoProfile', '-Command', 'Get-CimInstance Win32_Process|%{$_.Name+"|"+$_.CommandLine}'], capture_output=True, text=True)
    if o.returncode or not o.stdout.strip(): raise RuntimeError('process list unavailable (fail closed)')
    return [l for l in o.stdout.splitlines() if BUSY.search(l) and 'Get-CimInstance' not in l]

def failures():
    f = []
    if not ACC.is_file(): return ['acceptance file missing']
    try: a = json.loads(ACC.read_text(encoding='utf-8-sig')); h = json.loads(HAND.read_text(encoding='utf-8-sig'))
    except Exception as e: return [f'unreadable json: {e}']
    def need(c, msg):
        if not c: f.append(msg)
    need(a.get('schema') == 1 and a.get('accepted_by') == 'codex', 'not an acceptance by codex (schema 1)')
    need(a.get('parity_pass') is True, 'productive NNUE parity not passed')
    for k in ('blunder_504_25k', 'blunder_504_12ms'):
        need(isinstance(a.get(k), int) and not isinstance(a.get(k), bool) and a[k] <= 8, f'{k} missing or > 8')
    need(a.get('holdout_no_regression') is True, 'holdout regression check not passed')
    s = a.get('sprt') or {}
    need(s.get('verdict') == 'H1' and s.get('baseline') == 'N5.1', 'strength SPRT vs N5.1 not H1')
    need(a.get('cpu_release_confirmed') is True and a.get('activation_approved') is True, 'no explicit CPU release / activation approval')
    net = h['candidate']['network']; need(a.get('candidate_net_sha256') == h['candidate']['network_sha256'], 'accepted net is not the handed-over net')
    try: need(sha(net) == a.get('candidate_net_sha256'), 'net file hash differs from accepted hash')
    except OSError: f.append('net file missing')
    ep = a.get('engine_path')
    try: need(bool(ep) and sha(ep) == a.get('engine_sha256'), 'engine file hash differs from accepted hash')
    except OSError: f.append('engine file missing')
    opts = a.get('uci_options') or {}
    need(opts.get('EvalFile') and Path(opts['EvalFile']).resolve() == Path(net).resolve(), 'uci_options.EvalFile must be the accepted net')
    try: busy = procs()
    except RuntimeError as e: busy = [str(e)]
    need(not busy, 'CPU/bot not idle: ' + '; '.join(busy)[:200])
    return f

def push(msg):
    for c in (['git', 'add', str(DOC)], ['git', 'commit', '-m', msg + '\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_0114tTx2JU6CRNBsoruZ41dc', '--', str(DOC)], ['git', 'push', 'origin', 'claude/n51-night']):
        subprocess.run(c, cwd=REPO, capture_output=True, text=True)

def doc(lines, mode='a'):
    DOC.parent.mkdir(parents=True, exist_ok=True)
    with DOC.open(mode, encoding='utf-8') as f: f.write('\n'.join(lines) + '\n')

def activate(a):
    import shutil, yaml
    ts = time.strftime('%Y%m%dT%H%M%S'); bk = LI / 'config-backups' / f'config.{ts}.pre-n6-activation.yml'
    bk.parent.mkdir(exist_ok=True); shutil.copy2(BOTCFG, bk)
    cfg = yaml.safe_load(BOTCFG.read_text(encoding='utf-8')); old = copy.deepcopy(cfg['engine'])
    ep = Path(a['engine_path']); cfg['engine']['dir'] = str(ep.parent); cfg['engine']['name'] = ep.name
    cfg['engine']['working_dir'] = str(ep.parent); cfg['engine']['uci_options'] = a['uci_options']
    BOTCFG.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding='utf-8')
    r = subprocess.run(['powershell', '-NoProfile', '-File', str(LI / 'start-blackthink.ps1')], capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()[-400:]
    if r.returncode:
        shutil.copy2(bk, BOTCFG)   # restore the paused, known-good config
        return False, f'start failed, config restored from {bk.name}: {out}'
    doc(['', f'## Activation {time.strftime("%F %T")}', f'- engine `{ep.name}` sha256 `{a["engine_sha256"]}`', f'- net sha256 `{a["candidate_net_sha256"]}`',
         f'- previous engine config backed up at `{bk}`', f'- acceptance: 504 gross errors {a["blunder_504_25k"]}/{a["blunder_504_12ms"]}, SPRT vs N5.1 {a["sprt"]}', f'- start output: {out}'])
    push('N6: Lichess bot activated with accepted candidate'); return True, out

def parse_games(since):
    res = []
    for p in sorted(PGN.glob('*.pgn'), key=lambda x: x.stat().st_mtime):
        if p.stat().st_mtime < since: continue
        t = p.read_text(encoding='utf-8', errors='replace'); h = dict(re.findall(r'\[(\w+) "([^"]*)"\]', t))
        if h.get('Result') in (None, '*'): continue
        me = 'white' if h.get('White', '').lower() == NAME else 'black' if h.get('Black', '').lower() == NAME else None
        if not me: continue
        r = h['Result']; sc = {'1-0': 1, '0-1': 0, '1/2-1/2': .5}.get(r, .5); sc = sc if me == 'white' else 1 - sc
        elo = lambda c: int(h.get(c + 'Elo', 0) or 0) if (h.get(c + 'Elo', '') or '').isdigit() else 0
        opp, mine = (elo('Black'), elo('White')) if me == 'white' else (elo('White'), elo('Black'))
        res.append(dict(id=h.get('GameId'), score=sc, term=h.get('Termination', ''), opp_elo=opp, my_elo=mine, ver=h.get('BlackthinkVersion', '')))
    return res

def severe(g, log_text):
    why = []
    if re.search(r'(?i)illegal move|illegal uci|invalid move', log_text): why.append('illegal move in client log')
    tf = [x for x in g if x['score'] == 0 and 'forfeit' in x['term'].lower()]
    if len(tf) >= 2: why.append(f'{len(tf)} games lost on time')
    rs = len(re.findall(r'(?i)engine process.*(died|terminated|crash)|restarting client|unexpected exit', log_text))
    if rs >= 2: why.append(f'{rs} engine/client crashes')
    if len(g) >= 5 and all(x['score'] == 0 for x in g[-5:]): why.append('5 consecutive losses')
    bad = [x for x in g if x['score'] == 0 and x['my_elo'] and x['opp_elo'] and x['opp_elo'] <= x['my_elo'] - 300]
    if len(bad) >= 3: why.append(f'{len(bad)} losses vs opponents >=300 Elo lower (gross-blunder proxy)')
    return why

def pause(why):
    (LOGS / 'supervisor.stop').touch()
    doc(['', f'## AUTO-PAUSE {time.strftime("%F %T")}'] + [f'- {w}' for w in why]); push('N6: Lichess bot auto-paused')

def monitor(t0, n=30):
    pos = {k: (LOGS / k).stat().st_size if (LOGS / k).exists() else 0 for k in ('stdout.log', 'stderr.log', 'supervisor.log')}
    seen = 0
    while True:
        time.sleep(120)
        txt = ''
        for k, o in pos.items():
            p = LOGS / k
            if p.exists() and p.stat().st_size > o: txt += p.read_bytes()[o:].decode('utf-8', 'replace')
        g = parse_games(t0); why = severe(g, txt)
        if why: pause(why); return False
        if len(g) != seen and len(g) % 5 == 0:
            seen = len(g); doc([f'- {time.strftime("%F %T")}: {len(g)} games, score {sum(x["score"] for x in g)}/{len(g)}']); push('N6: Lichess monitor update')
        if len(g) >= n:
            doc(['', f'## 30-game result {time.strftime("%F %T")}', f'- games {len(g)}, W/D/L {sum(x["score"]==1 for x in g)}/{sum(x["score"]==.5 for x in g)}/{sum(x["score"]==0 for x in g)}',
                 f'- time losses {sum(1 for x in g if x["score"]==0 and "forfeit" in x["term"].lower())}, no severe trigger fired (illegal moves/crashes/time/gross-loss proxy). Bot stays online; this is not a strength measurement.'])
            push('N6: Lichess 30-game monitoring complete'); return True

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('mode', choices=('gate', 'run'))
    a = p.parse_args()
    if a.mode == 'gate':
        f = failures(); print(json.dumps(dict(ok=not f, missing=f), indent=1)); return
    doc(['# N6 Lichess activation log', '', f'{time.strftime("%F %T")}: waiting for Codex acceptance ({ACC.name}); bot stays paused until every condition holds.'], 'w'); push('N6: Lichess activation gate armed')
    while True:
        f = failures()
        if not f: break
        time.sleep(300)
    acc = json.loads(ACC.read_text(encoding='utf-8-sig')); t0 = time.time()
    ok, msg = activate(acc)
    if not ok: doc(['', f'## Activation failed {time.strftime("%F %T")}', msg]); push('N6: Lichess activation failed, bot paused'); return
    monitor(t0)

if __name__ == '__main__': main()
