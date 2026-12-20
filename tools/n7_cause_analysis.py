#!/usr/bin/env python3
"""Cause analysis of confirmed critical Blackthink errors (blunder audit pilot).  Diagnostic only; Stockfish is NEVER a training source.

For every (net, case) with ONE engine binary (abl.exe = release 0.6.0 source + Diag* options, default = identical search; verified by `selfcheck`)
and identical settings (Hash 64, Threads 1, ucinewgame before every search, fixed node budgets):
  * free search at 25k / 100k / 500k / 2M nodes (+5M if still unsolved at 2M)
  * forced search of the Stockfish reference move (searchmoves best) and of the move played in the game (searchmoves played), same budgets
  * static net evaluation after best / after played (mover's view)
  * controlled ablations (default off-switches, one technique at a time + all together): NMP, LMR, RFP, futility, SEE pruning, qsearch SEE filter,
    TT cutoff, and the (default-off) king-pressure guards; at 100k / 500k / 2M (+5M if unsolved)
A move is judged with Stockfish at an EQUAL fixed budget (1M nodes, searchmoves <move>) for the reference move and for the engine's choice:
  ok = same move as reference or loss < 60 cp.   Classification rules: see classify().  Ambiguous -> 'ungeklaert'."""
import argparse, json, re, subprocess, sys, time, threading, hashlib, statistics
import concurrent.futures as cf
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'
ENG = R / 'n7' / 'build' / 'abl.exe'
GAME_EXE = R / 'release-test' / 'pkg-a11w-superseded-af5fc64c' / 'blackthink.exe'   # the exe that played the night games (name string differs only)
REL_EXE = R / 'release-test' / 'pkg-a11w' / 'blackthink.exe'                         # 0.6.0
SF = W / 'stockfish' / 'stockfish' / 'stockfish-windows-x86-64-universal.exe'
NETS = {n: R / 'champions' / f'h512-{n}.bnn' for n in ('a11w', 'a12c0', 'a13c0')}
BUD = [25_000, 100_000, 500_000, 2_000_000]; TOP = 5_000_000; ABL_BUD = [100_000, 500_000, 2_000_000]; SF_NODES = 1_000_000; OK_CP = 60
DEF = {'DiagNoNMP': 0, 'DiagNoLMR': 0, 'DiagNoRFP': 0, 'DiagNoQSEE': 0, 'DiagNoTTCut': 0, 'Futility': 1, 'SEEPrune': 1, 'GuardKingPressure': 0}
ABL = {'NMP': {'DiagNoNMP': 1}, 'LMR': {'DiagNoLMR': 1}, 'RFP': {'DiagNoRFP': 1}, 'FUT': {'Futility': 0}, 'SEEP': {'SEEPrune': 0}, 'QSEE': {'DiagNoQSEE': 1}, 'TTCUT': {'DiagNoTTCut': 1},
       'KPG1': {'GuardKingPressure': 1}, 'KPG2': {'GuardKingPressure': 2},
       'ALL': {'DiagNoNMP': 1, 'DiagNoLMR': 1, 'DiagNoRFP': 1, 'Futility': 0, 'SEEPrune': 0}}
SINGLE = ['NMP', 'LMR', 'RFP', 'FUT', 'SEEP', 'QSEE', 'TTCUT']; KPG = ['KPG1', 'KPG2']
NAME = {'NMP': 'Null-Move-Pruning', 'LMR': 'LMR (Reduktion; Move-Ordering nicht trennbar)', 'RFP': 'Reverse-Futility', 'FUT': 'Futility-Pruning', 'SEEP': 'SEE-Pruning (Hauptsuche)',
        'QSEE': 'Quiescence-SEE-Filter', 'TTCUT': 'TT-Cutoff', 'KPG1': 'Königsdruck-Guard 1', 'KPG2': 'Königsdruck-Guard 2'}
MATE = 30000

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def num(sc, v): return (MATE - abs(v)) * (1 if v > 0 else -1) if sc == 'mate' else v

class Proc:
    def __init__(s, exe, opts=None):
        s.p = subprocess.Popen([str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1, creationflags=0x4000)
        s.send('uci'); s.wait('uciok')
        for k, v in (opts or {}).items(): s.send(f'setoption name {k} value {v}')
        s.ready()
    def send(s, l): s.p.stdin.write(l + '\n'); s.p.stdin.flush()
    def wait(s, tok):
        out = []
        while True:
            l = s.p.stdout.readline()
            if not l: raise RuntimeError('engine died')
            out.append(l.rstrip())
            if l.startswith(tok): return out
    def ready(s): s.send('isready'); s.wait('readyok')
    def setopts(s, d):
        for k, v in d.items(): s.send(f'setoption name {k} value {v}')
        s.ready()
    def search(s, fen, nodes, moves=None, startmoves=None):
        s.send('ucinewgame'); s.ready()
        s.send(f'position fen {fen}' + (f' moves {" ".join(startmoves)}' if startmoves else ''))
        s.send(f'go nodes {nodes}' + (f' searchmoves {" ".join(moves)}' if moves else ''))
        lines = s.wait('bestmove'); bm = lines[-1].split()[1]; info = None
        for l in lines:
            if l.startswith('info') and ' score ' in l and ' pv ' in l: info = l
        sc = 0; d = 0; nd = 0
        if info:
            t = info.split(); i = t.index('score'); sc = num(t[i + 1], int(t[i + 2]))
            d = int(t[t.index('depth') + 1]) if 'depth' in t else 0; nd = int(t[t.index('nodes') + 1]) if 'nodes' in t else 0
        return {'move': bm, 'score': sc, 'depth': d, 'nodes': nd}
    def static(s, fen, startmoves=None):
        s.send(f'position fen {fen}' + (f' moves {" ".join(startmoves)}' if startmoves else '')); s.send('eval'); s.send('isready')
        for l in s.wait('readyok'):
            if l.startswith('info string eval') and 'classical' not in l.split()[3]: return int(l.split()[3])
    def close(s):
        try: s.send('quit'); s.p.wait(5)
        except Exception: s.p.kill()

class SFRef:
    """equal-budget Stockfish value (cp, mover's view) of one root move; cached"""
    cache = {}; lock = threading.Lock(); tl = threading.local()
    @classmethod
    def proc(c):
        if not hasattr(c.tl, 'p'): c.tl.p = Proc(SF, {'Threads': 1, 'Hash': 64})
        return c.tl.p
    @classmethod
    def value(c, fen, move):
        k = (fen, move)
        with c.lock:
            if k in c.cache: return c.cache[k]
        v = c.proc().search(fen, SF_NODES, moves=[move])['score']
        with c.lock: c.cache[k] = v
        return v

def parse_cases(md):
    s = Path(md).read_text(encoding='utf-8'); i = s.index('## Critical Blackthink'); j = s.index('## Named games'); cases = []
    for l in s[i:j].splitlines():
        if not l.startswith('| ') or l.startswith('| game') or l.startswith('|---'): continue
        p = [x.strip() for x in l.strip('|').split('|')]
        m = re.match(r'(\S+) R([\d.]+)', p[0]); pl = re.search(r'\((\w+)\)', p[3]).group(1); fen = re.search(r'`([^`]+)`', p[9]).group(1)
        if int(p[6]) < 100: continue   # only rechecked-confirmed (>= 100 cp at 5M SF nodes)
        cases.append({'id': f'{m.group(1)}_R{m.group(2)}_m{p[1]}', 'opp': m.group(1), 'round': m.group(2), 'movenr': int(p[1]), 'stm': p[2], 'played': pl, 'san': p[3].split(' (')[0],
                      'best': p[4], 'loss_base': int(p[5]), 'loss_recheck': int(p[6]), 'wdl_before': p[7], 'wdl_after': p[8], 'fen': fen})
    return cases

def loss_of(fen, best, move):
    if move == best: return 0
    return max(0, SFRef.value(fen, best) - SFRef.value(fen, move))

def run_task(net, c, out):
    f = out / f'{net}__{c["id"]}.json'
    if f.exists(): return f
    t0 = time.time(); e = Proc(ENG, {'Hash': 64, 'Threads': 1, 'EvalFile': NETS[net]}); fen = c['fen']; b, p = c['best'], c['played']
    try:
        r = {'net': net, 'case': c, 'static': {}, 'free': {}, 'fb': {}, 'fp': {}, 'abl': {}}
        r['static'] = {'parent_stm': e.static(fen), 'child_best': -e.static(fen, [b]), 'child_played': -e.static(fen, [p])}   # mover's view
        def ok(mv): return mv == b or loss_of(fen, b, mv) < OK_CP
        def free(n, store):
            x = e.search(fen, n); x['ok'] = ok(x['move']); x['sf_loss'] = 0 if x['move'] == b else loss_of(fen, b, x['move']); store[str(n)] = x; return x['ok']
        for n in BUD: free(n, r['free'])
        top = not r['free'][str(BUD[-1])]['ok']
        if top: free(TOP, r['free'])
        for n in BUD + ([TOP] if top else []):
            r['fb'][str(n)] = e.search(fen, n, moves=[b]); r['fp'][str(n)] = e.search(fen, n, moves=[p])
        for a, cfg in ABL.items():
            e.setopts({**DEF, **cfg}); st = {}
            for n in ABL_BUD + ([TOP] if top else []):
                if n == TOP and st.get(str(ABL_BUD[-1]), {}).get('ok'): continue
                free(n, st)
            r['abl'][a] = st; e.setopts(DEF)
        r['seconds'] = round(time.time() - t0, 1)
        f.write_text(json.dumps(r, indent=1)); return f
    finally: e.close()

def selfcheck(cases, out):
    """abl.exe (default) must reproduce bestmove/score/nodes of the game exe and of the 0.6.0 exe on all cases (A11W net)."""
    res = []
    for exe in (GAME_EXE, REL_EXE):
        e = Proc(exe, {'Hash': 64, 'Threads': 1, 'EvalFile': NETS['a11w']}); a = Proc(ENG, {'Hash': 64, 'Threads': 1, 'EvalFile': NETS['a11w']}); diff = 0; n = 0
        for c in cases:
            for nd in (25_000, 500_000):
                x = e.search(c['fen'], nd); y = a.search(c['fen'], nd); n += 1
                if (x['move'], x['score'], x['nodes']) != (y['move'], y['score'], y['nodes']): diff += 1
        e.close(); a.close(); res.append({'reference_exe': str(exe), 'sha256': sha(exe), 'searches': n, 'differences': diff})
    (out / 'selfcheck.json').write_text(json.dumps(res, indent=1)); return res

def nstar(fr):
    ks = sorted(int(k) for k in fr); best = None
    for k in reversed(ks):
        if fr[str(k)]['ok']: best = k
        else: break
    return best

def classify(r):
    fr = r['free']; ns = nstar(fr); ks = sorted(int(k) for k in fr); fail = [k for k in ks if not fr[str(k)]['ok']]
    if ns == ks[0]: return 'NR', 'nicht reproduziert: Zug schon bei 25k gefunden (Fehler im Spiel durch Zeitkontrolle/Netz/Zufall)', {}
    A = r['abl']; failabl = [k for k in ABL_BUD + [TOP] if str(k) in fr and not fr[str(k)]['ok']]
    fixes = {a: all(A[a].get(str(k), {}).get('ok') for k in failabl) if failabl else False for a in ABL}
    fixed_single = [a for a in SINGLE if fixes[a]]; fixed_kp = [a for a in KPG if fixes[a]]; ev = []
    fb = r['fb']; fp = r['fp']; kmax = str(ks[-1]); gap = fb[kmax]['score'] - fp[kmax]['score']
    ev.append(f'N*={ns if ns else "nie"}; erzwungen best-played @{kmax}: {gap:+d} cp')
    if ns is None:   # unsolved at max budget
        if len(fixed_single) + len(fixed_kp) == 0 and not fixes['ALL']:
            if gap <= 30: return 'EVAL', 'NN-Bewertungsfehler (tiefenresistent): bis 5M ungelöst, erzwungener Referenzzug wird nicht besser bewertet als der gespielte; keine Ablation hilft', {}
            return 'SEL', f'ungeklärt (Suche wählt trotz höherer Bewertung des erzwungenen Referenzzugs (+{gap} cp) anderen Zug; keine Ablation hilft)', {}
    if len(failabl) >= 1:
        if len(fixed_single) == 1 and not fixed_kp: a = fixed_single[0]; return a, f'Technik-sensitiv: nur Abschalten von {NAME[a]} behebt (Budgets {failabl})', {}
        if not fixed_single and fixed_kp: return 'KING', f'Königsdruck-Guard behebt ({"/".join(fixed_kp)}); sonst keine Einzel-Technik', {}
        if ns is None and len(fixed_single) >= 2: return 'MULTI', 'mehrere Techniken einzeln hinreichend ({}) -> kombiniert/Baumform, nicht eindeutig'.format('/'.join(fixed_single)), {}
        if ns is None and not fixed_single and fixes['ALL']: return 'COMB', 'nur alle Prunings zusammen abgeschaltet behebt -> Kombination, ungeklärt', {}
    if ns is not None: return 'HOR', f'Suchhorizont/Budget: stabil gelöst ab {ns} Knoten; keine Technik-Ablation behebt eindeutig', {}
    return 'UNK', 'ungeklärt', {}

LABEL = {'NR': 'nicht reproduziert', 'EVAL': 'NN-Bewertung (tiefenresistent)', 'SEL': 'ungeklärt: Auswahlproblem', 'HOR': 'Suchhorizont/Budget', 'KING': 'Königsverteidigung (Guard-sensitiv)', 'MULTI': 'mehrere Techniken (ungeklärt)',
         'COMB': 'nur Kombination (ungeklärt)', 'UNK': 'ungeklärt', **{a: NAME[a] for a in NAME}}

def report(out, cases, meta):
    recs = {}
    for f in out.glob('*__*.json'):
        r = json.loads(f.read_text()); recs[(r['net'], r['case']['id'])] = r
    nets = [n for n in NETS if any(k[0] == n for k in recs)]; md = []; ids = [c['id'] for c in cases]
    md += ['# Cause analysis of the confirmed critical errors (pilot, 33 cases)', '', '*Diagnostic only. Reference = Stockfish 19 at equal fixed budget (1M nodes) for the reference move and the engine move; Stockfish is never used for training. '
           'Cases come from A11W games (selected because A11W erred => regression to the mean favours any other net).*', '', '## Setup', '']
    for k, v in meta.items(): md.append(f'- {k}: {v}')
    sc = json.loads((out / 'selfcheck.json').read_text()) if (out / 'selfcheck.json').exists() else []
    for s in sc: md.append(f'- selfcheck vs {Path(s["reference_exe"]).parent.name}: {s["differences"]} differences in {s["searches"]} searches (bestmove, score, nodes at 25k and 500k, A11W)')
    for net in nets:
        md += ['', f'## Net {net}: per case (ok = reference move or SF loss < {OK_CP} cp)', '', '| case | played | SF best | loss (SF 5M) | 25k | 100k | 500k | 2M | 5M | N* | static best/played (cp) | forced best−played @500k / @max | class |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
        cnt = {}
        for i in ids:
            r = recs.get((net, i))
            if not r: continue
            c = r['case']; fr = r['free']; cell = lambda n: (('✓ ' if fr[str(n)]['ok'] else '✗ ') + fr[str(n)]['move']) if str(n) in fr else '–'
            ks = sorted(int(k) for k in fr); mx = str(ks[-1]); lab, why, _ = classify(r); cnt[lab] = cnt.get(lab, 0) + 1; ns = nstar(fr)
            md.append(f'| {i} | {c["played"]} | {c["best"]} | {c["loss_recheck"]} | {cell(25000)} | {cell(100000)} | {cell(500000)} | {cell(2000000)} | {cell(TOP)} | {ns if ns else "–"} | {r["static"]["child_best"]}/{r["static"]["child_played"]} | '
                      f'{r["fb"]["500000"]["score"] - r["fp"]["500000"]["score"]:+d} / {r["fb"][mx]["score"] - r["fp"][mx]["score"]:+d} | {LABEL[lab]} |')
        md += ['', 'Classes: ' + ', '.join(f'{LABEL[k]} {v}' for k, v in sorted(cnt.items(), key=lambda x: -x[1]))]
    md += ['', '## Net comparison on the same positions', '', '| net | cases | solved free search @25k | @100k | @500k | @2M | solved at max budget | median N* (solved only) | not reproduced | unresolved (EVAL/SEL/UNK) |', '|---|---|---|---|---|---|---|---|---|---|']
    for net in nets:
        rs = [recs[(net, i)] for i in ids if (net, i) in recs]; n = len(rs)
        sol = lambda b: sum(1 for r in rs if r['free'][str(b)]['ok'])
        stars = [nstar(r['free']) for r in rs if nstar(r['free'])]; cl = [classify(r)[0] for r in rs]
        md.append(f'| {net} | {n} | {sol(25000)} | {sol(100000)} | {sol(500000)} | {sol(2000000)} | {sum(1 for r in rs if nstar(r["free"]))} | {int(statistics.median(stars)) if stars else "–"} | {cl.count("NR")} | {sum(cl.count(x) for x in ("EVAL", "SEL", "UNK", "COMB", "MULTI"))} |')
    md += ['', '## Ablation sensitivity vs control rate (all nets)', '', 'fix = default failed at that budget, ablation ok; harm = default ok, ablation not ok (noise level of fixed-node tree changes).', '', '| ablation | fixes | harms | (budget points with default failed / ok) |', '|---|---|---|---|']
    for a in ABL:
        fx = hm = nf = no = 0
        for r in recs.values():
            for k, v in r['abl'][a].items():
                d = r['free'].get(k)
                if not d: continue
                if d['ok']: no += 1; hm += 0 if v['ok'] else 1
                else: nf += 1; fx += 1 if v['ok'] else 0
        md.append(f'| {a} | {fx} | {hm} | {nf} / {no} |')
    md += ['', '## Method and limits', '', '- Classes are rule-based (classify() in n7_cause_analysis.py) and marked "ungeklärt" when no rule applies; a single-technique class needs that ablation to repair ALL budgets where the default fails.',
           '- Fixed-node ablations change the tree shape; an ablation that repairs a case shows sensitivity, not a proven bug. The harm column above is the noise level.',
           '- Move ordering cannot be switched off on its own: LMR/ordering are reported together. King defence is only tested through the (default-off) king-pressure guards.',
           '- No change was made to Blackthink for any single position; the analysis binary only exposes default-off switches (selfcheck above).', '- 33 cases from 20 games: small, non-independent sample; no strength claim.']
    (out / 'cause-analysis.md').write_text('\n'.join(md), encoding='utf-8'); return out / 'cause-analysis.md'

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('cmd', choices=['run', 'report']); ap.add_argument('--cases', default=str(R / 'blunder-audit' / 'pilot' / 'analysis.md'))
    ap.add_argument('--out', default=str(R / 'blunder-audit' / 'cause')); ap.add_argument('--workers', type=int, default=4); ap.add_argument('--nets', default='a11w,a12c0,a13c0'); ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); cases = parse_cases(a.cases)
    if a.limit: cases = cases[:a.limit]
    nets = a.nets.split(',')
    meta = {'engine analysis binary': f'{ENG.name} sha256 {sha(ENG)} (0.6.0 source 81a32c7 + default-off Diag switches, branch claude/n7-ablation)', 'nets': ', '.join(f'{n} {sha(NETS[n])[:12]}' for n in nets),
            'Stockfish': f'19, sha256 {sha(SF)[:12]}, {SF_NODES} nodes, Threads 1, Hash 64', 'budgets': f'{BUD} (+{TOP} if unsolved); ablation budgets {ABL_BUD}', 'cases': str(len(cases))}
    if a.cmd == 'run':
        (out / 'meta.json').write_text(json.dumps(meta, indent=1))
        if not (out / 'selfcheck.json').exists():
            r = selfcheck(cases, out); print('selfcheck', r, flush=True)
            if any(x['differences'] for x in r): print('SELFCHECK FAILED'); return 2
        jobs = [(n, c) for c in cases for n in nets]; t0 = time.time(); done = 0
        with cf.ThreadPoolExecutor(a.workers) as ex:
            futs = [ex.submit(run_task, n, c, out) for n, c in jobs]
            for f in cf.as_completed(futs):
                f.result(); done += 1; print(f'{time.strftime("%H:%M:%S")} {done}/{len(jobs)} ({time.time() - t0:.0f}s)', flush=True)
    print(report(out, cases, meta)); return 0
if __name__ == '__main__': sys.exit(main())
