#!/usr/bin/env python3
"""Cumulative generation ledger (read-only): one row per orchestrator candidate (gen 6-12) from auto/state.json, auto/auto.log, sprt logs.
Columns: candidate, REAL reference (the baseline the SPRT actually used), training data rows, selfplay budget (games x nodes of the generation's variant), recipe,
fixed-node Elo [95 % CI] (fixed-node 25k-node matches), time-based Elo [CI] (3+0.03 STC, only where run), SPRT decisions, compute (training s, SPRT wall s, selfplay wall-clock, generation wall-clock),
champion status.  Elo values of different tests/references are NEVER summed; a per-compute-hour figure is shown only per single step and test type.
Usage: python n6_gen_ledger.py --root <gen2-run> --out-md <file.md> --out-json <file.json>"""
import argparse, json, re, sys, datetime as dt
from pathlib import Path

VARIANTS = [{'epochs': 12, 'lr': 3e-4, 'prev': 1, 'games': 200000, 'nodes': 2500}, {'epochs': 16, 'lr': 3e-4, 'prev': 3, 'games': 200000, 'nodes': 2500},
            {'epochs': 16, 'lr': 5e-4, 'prev': 3, 'games': 120000, 'nodes': 5000}, {'epochs': 20, 'lr': 2e-4, 'prev': 4, 'games': 200000, 'nodes': 2500},
            {'epochs': 12, 'lr': 3e-4, 'prev': 1, 'games': 50000, 'nodes': 10000}]
T = lambda s: dt.datetime.strptime(s, '%Y-%m-%d %H:%M:%S')
ELO = re.compile(r'Elo ([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]')


def elo_of(v):
    """v = [decision, [text lines], dict|None] -> (elo, lo, hi, pairs) preferring the structured dict, else the 'decision-point' text."""
    if not v: return None
    d = v[2] if len(v) > 2 and isinstance(v[2], dict) else None
    if d and 'elo' in d: return d['elo'], d.get('lo'), d.get('hi'), d.get('pairs')
    m = ELO.search(' '.join(v[1]) if len(v) > 1 else '')
    p = re.search(r'pairs\s+(\d+)', ' '.join(v[1]) if len(v) > 1 else '')
    return (float(m.group(1)), float(m.group(2)), float(m.group(3)), int(p.group(1)) if p else None) if m else None


def sprt_wall(R, cand, ref, stc=False):
    f = R / 'sprt' / f'{cand}-vs-{ref}{"-stc" if stc else ""}.log'
    try: m = re.findall(r'wall time\s+(\d+)', f.read_text(errors='ignore')); return int(m[-1]) if m else None
    except OSError: return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--out-md', required=True); ap.add_argument('--out-json', required=True); a = ap.parse_args()
    R = Path(a.root); st = json.loads((R / 'auto/state.json').read_text(encoding='utf-8-sig')); log = (R / 'auto/auto.log').read_text(encoding='utf-8', errors='ignore').splitlines()
    starts = {}; sp_exit = {}
    for ln in log:
        m = re.match(r'(\S+ \S+) gen (\d+): teacher (\S+) variant (\d+)', ln)
        if m: starts.setdefault(int(m.group(2)), []).append((T(m.group(1)), m.group(3), int(m.group(4))))
        m = re.match(r'(\S+ \S+) selfplay-(\d+) exit 0', ln)
        if m: sp_exit[int(m.group(2))] = T(m.group(1))
    promoted = {h['name']: h for h in st['history']}; rows = []
    ks = sorted(st['gens'], key=int)
    for i, k in enumerate(ks):
        G = st['gens'][k]; kk = int(k); V = VARIANTS[int(G.get('variant', 0))]; dta = G.get('data') or {}
        s0 = starts.get(kk, [None])[-1]; s0 = s0[0] if s0 else None
        nxt = starts.get(kk + 1, [None])[-1]; nxt = nxt[0] if nxt else None
        sp_wall = (sp_exit[kk] - s0).total_seconds() if s0 and kk in sp_exit and sp_exit[kk] > s0 else None
        gen_wall = (nxt - s0).total_seconds() if s0 and nxt else None
        act = (sp_wall or 0) + sum((C0.get('train_seconds') or 0) + (sprt_wall(R, n0, C0.get('fixed_vs')) or 0) + (sprt_wall(R, n0, (promoted.get(n0, {}).get('evidence', {}) or {}).get('vs'), True) or 0)
                                   for n0, C0 in G.get('cands', {}).items() if C0.get('fixed_vs'))   # selfplay + all trainings + all SPRT wall times of the generation (qc/export minutes not included)
        for name, C in G.get('cands', {}).items():
            rec = next((r for r in G.get('recipes', []) if (name == f'h512-a{k}{r.get("tag", "")}')), None) or {}
            ep = C.get('epochs', rec.get('epochs', V['epochs'])); lr = C.get('lr', rec.get('lr', V['lr'])); lam = C.get('lam', rec.get('lam'))
            fx = elo_of(C.get('fixed')); sc = elo_of(C.get('stc')); ref_f = C.get('fixed_vs'); h = promoted.get(name); ref_s = (h or {}).get('evidence', {}).get('vs') if h else None
            if ref_f is None and h: ref_f = h.get('previous')
            final = C.get('final'); conf = (h or {}).get('confirmation') if h else None
            rows.append({'gen': kk, 'candidate': name, 'teacher': G.get('teacher_name'), 'reference_fixed': ref_f, 'reference_stc': ref_s if sc else None,
                         'train_rows': dta.get('train_rows'), 'selfplay_games': V['games'], 'selfplay_nodes': V['nodes'], 'init': C.get('init', rec.get('init')), 'wdl_lambda': lam,
                         'epochs': ep, 'lr': lr, 'prev_pools': C.get('prev', rec.get('prev', V['prev'])),
                         'fixed_elo': fx, 'fixed_decision': (C.get('fixed') or [None])[0], 'stc_elo': sc, 'stc_decision': (C.get('stc') or [None])[0], 'final': final,
                         'train_s': C.get('train_seconds'), 'sprt_fixed_wall_s': sprt_wall(R, name, ref_f) if ref_f else None, 'selfplay_wall_s': sp_wall, 'generation_wall_s': gen_wall, 'generation_active_compute_s': act or None,
                         'champion_status': conf, 'val_loss_last': C.get('val_loss_last')})
    Path(a.out_json).write_text(json.dumps({'generated': dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'rows': rows, 'champion_now': st['champion']['name'], 'champion_confirmation_label': st['champion'].get('confirmation')}, indent=1))
    f1 = lambda e: 'n/a' if not e else f'{e[0]:+.1f} [{e[1]:+.1f}, {e[2]:+.1f}] (n={e[3]})'
    hrs = lambda s: 'n/a' if s is None else f'{s / 3600:.2f}'
    L = ['# Generation ledger (reconstructed, read-only)', '', f'Generated {dt.datetime.now():%Y-%m-%d %H:%M} from `auto/state.json`, `auto/auto.log`, `sprt/*.log`. Orchestrator generations 5-12 only (earlier N5.1 / H512-25M / C4 steps are not in this state file).',
         '', '**Reading rules.** Elo values come from *different tests and references* (fixed-node 25k-node SPRT vs the then-champion; time-based 3+0.03 only where it was run). They are never summed or chained. '
         '"wall" = wall-clock including pauses/quiet phases (not pure compute); "train" and "SPRT wall" are measured stage times. An H0 reject after the fixed-node test has no time-based test.', '',
         '| gen | candidate | real reference (fixed / STC) | train rows | selfplay | recipe | fixed-node Elo [95 % CI] | SPRT fixed | time-based Elo 3+0.03 [CI] | SPRT STC | outcome | status | train h | SPRT-fixed h | selfplay wall h | gen active compute h | gen wall-clock h |', '|' + '---|' * 17]
    for r in rows:
        rec = f'{r["init"]}, λ{r["wdl_lambda"]}, {r["epochs"]} ep, lr {r["lr"]}, pool {r["prev_pools"]}'
        L.append(f'| {r["gen"]} | {r["candidate"]} | {r["reference_fixed"] or "n/a"} / {r["reference_stc"] or "-"} | {r["train_rows"] or "n/a"} | {r["selfplay_games"]}x{r["selfplay_nodes"]} | {rec} | {f1(r["fixed_elo"])} | {r["fixed_decision"] or "-"} | {f1(r["stc_elo"])} | {r["stc_decision"] or "-"} | {r["final"] or "open"} | {r["champion_status"] or "-"} | {hrs(r["train_s"])} | {hrs(r["sprt_fixed_wall_s"])} | {hrs(r["selfplay_wall_s"])} | {hrs(r["generation_active_compute_s"])} | {hrs(r["generation_wall_s"])} |')
    L += ['', '## Per-step gain vs. compute (single steps, same test type only)', '', '| gen | promoted | fixed-node Elo vs ref | generation active compute h | Elo per active compute hour (indicative: one candidate vs the whole generation cost) | confirmation |', '|---|---|---|---|---|---|']
    for r in rows:
        if str(r['final'] or '').startswith('PROMOTED') and r['fixed_elo']:
            gw = r['generation_active_compute_s']; L.append(f'| {r["gen"]} | {r["candidate"]} | {r["fixed_elo"][0]:+.1f} [{r["fixed_elo"][1]:+.1f}, {r["fixed_elo"][2]:+.1f}] vs {r["reference_fixed"]} | {hrs(gw)} | {"n/a" if not gw else f"{r["fixed_elo"][0] / (gw / 3600):+.1f}"} | {r["champion_status"]} |')
    L += ['', '## Long-confirmation results recorded by the orchestrator (3+0.03, vs the last "confirmed" champion)', '', '| time | candidate | vs | verdict | Elo [CI] | note |', '|---|---|---|---|---|---|']
    for ln in (R / 'auto/results.jsonl').read_text(encoding='utf-8-sig', errors='ignore').splitlines():
        try: d = json.loads(ln)
        except ValueError: continue
        if d.get('status') in ('CONFIRMED', 'REVERTED-TO-CONFIRMED'):
            ev = d['evidence']; e = elo_of(ev.get('verdict')); note = 'result of the run at 12:25-12:33 on 2026-12-19; the owner marked the A11W STC test of this period as contaminated (concurrent load) -> NOT accepted as clean confirmation' if (d['candidate'] == 'h512-a11w' and d['status'] == 'CONFIRMED') else ''
            L.append(f'| {d["time"]} | {d["candidate"]} | {ev.get("vs")} | {d["status"]} ({ev["verdict"][0]}) | {f1(e)} | {note} |')
    L += ['', f'Current orchestrator champion label: **{st["champion"]["name"]}** ({st["champion"].get("confirmation")}). Note: this label is the orchestrator\'s; see the confirmation review in the status report before treating it as externally confirmed.']
    Path(a.out_md).write_text('\n'.join(L) + '\n', encoding='utf-8'); print(f'{len(rows)} rows ->', a.out_md)


if __name__ == '__main__': main()
