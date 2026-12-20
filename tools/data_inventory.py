"""Training data inventory (metadata only: run.json, QC logs, pack manifests, state.json, directory sizes). Read-only, light I/O."""
import json, os, sys
from pathlib import Path
R = Path(sys.argv[1]); s = json.load(open(R / 'auto/state.json'))
def size(p):
    t = 0
    for r, _, fs in os.walk(p):
        for f in fs:
            try: t += os.path.getsize(os.path.join(r, f))
            except OSError: pass
    return t / 2**30
rows = ['| Gen | teacher | teacher sha256[:12] | games | nodes/move | rand plies | seed | sampled rows (acc.+excl.) | excluded/dup | train rows | val rows | pool (prev) | selfplay dir GiB | pack GiB | train-pool GiB |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
for k in range(6, 15):
    g = s['gens'].get(str(k), {}); sp = R / f'sp-auto-{k}'; rj = {}
    try: rj = json.load(open(sp / 'run.json'))
    except Exception: pass
    q = {}
    try: q = json.load(open(R / f'auto-qc-{k}.log')).get('splits', {})
    except Exception: pass
    ex = sum(v.get('excluded_or_duplicate', 0) for v in q.values()); acc = sum(v.get('rows', 0) for v in q.values())
    pools = g.get('pools'); pools = pools if isinstance(pools, dict) else {}
    pv = {kk: len(vv) for kk, vv in pools.items()} if pools else {}
    tp = sum(size(R / f'pack-auto-{k}-train-p{p}') for p in (4,) if (R / f'pack-auto-{k}-train-p{p}').exists())
    rows.append(f"| {k} | {g.get('teacher_name')} | {str(rj.get('network_sha256',''))[:12]} | {rj.get('games','?')} | {rj.get('nodes','?')} | {rj.get('random_plies','?')} | {rj.get('seed', g.get('seed'))} | {acc+ex or '?'} | {ex or '?'} | {q.get('train',{}).get('rows', g.get('data',{}).get('train_rows','?'))} | {q.get('validation',{}).get('rows', g.get('data',{}).get('val_rows','?'))} | {pv or '-'} | {size(sp):.2f} | {size(R / f'pack-auto-{k}'):.2f} | {tp:.2f} |")
print('\n'.join(rows))
tot = sum(size(p) for p in R.glob('pack-auto-*')) + sum(size(p) for p in R.glob('sp-auto-*')); print(f'\nTOTAL disk of all packs and self-play dirs: {tot:.1f} GiB')
