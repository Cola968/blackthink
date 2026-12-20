#!/usr/bin/env python3
"""Read-only export of finished calibration games to an analysis folder (no engine runs). Usage: n6_calib_export.py <src_dir> <out_dir>"""
import csv, json, re, sys, hashlib
from pathlib import Path
src, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
meta = json.loads((src / 'engines.json').read_text()); BT = 'Blackthink A11W (exe af5fc64c, net dbf0e5be)'
names = {'zangdar-2.30': 'Zangdar 2.30', 'drofa-4.1.0': 'Drofa 4.1.0', 'cadie-2.1': 'Cadie 2.1', 'blackmarlin-5.0': 'Black Marlin 5.0', 'princhess-0.19.0': 'Princhess 0.19.0', 'stash-33': 'Stash 33.0', 'stash-37': 'Stash 37.0', 'stash-30': 'Stash 30.0', 'stash-25': 'Stash 25.0', 'koivisto-8.0': 'Koivisto 8.0'}
rows = []; summary = {}
for st in sorted(src.glob('*.state.jsonl')):
    key = st.name.split('.state')[0]; opp = names.get(key, key); pgns = []; n = 0
    for line in st.read_text().splitlines():
        r = json.loads(line); n += 1
        for k, g in enumerate(r['pgn']):
            cand_white = '[White "candidate"]' in g
            g2 = g.replace('[White "candidate"]', f'[White "{BT}"]').replace('[Black "baseline"]', f'[Black "{opp}"]').replace('[White "baseline"]', f'[White "{opp}"]').replace('[Black "candidate"]', f'[Black "{BT}"]')
            g2 = g2.replace('[Event "Blackthink SPRT"]', f'[Event "Night calibration 2026-12-20, 10+0.1, Threads=1, Hash=64, vs {opp}"]')
            pgns.append(g2.strip())
            rows.append({'opponent': opp, 'pair_idx': r['idx'], 'game_in_pair': k + 1, 'blackthink_color': 'white' if cand_white else 'black', 'blackthink_points': r['game_points'][k] if len(r['game_points']) > k else '', 'pair_penta_class': r['penta'], 'forfeits': json.dumps(r['forfeits'])})
    (out / f'{key}.pgn').write_text('\n\n'.join(pgns) + '\n', encoding='utf-8'); (out / f'{key}.pairs.jsonl').write_bytes(st.read_bytes()); summary[opp] = {'finished_pairs': n, 'games': 2 * n}
with open(out / 'games.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
eng = {'blackthink': {'name': BT, 'exe_sha256': meta['blackthink_exe'], 'net_sha256': meta['blackthink_net'], 'note': 'binary reports "id name Blackthink 0.4" (pre-rename build); search/net identical to 0.6.0'}, 'tc': meta['tc'], 'concurrency': meta['concurrency'], 'threads_per_engine': 1, 'hash_mb': 64,
       'opponents': ({names.get(k, k): {'sha256': v['sha256'], 'file': Path(v['path']).name} for k, v in meta['engines'].items()} if 'engines' in meta else {names.get(k, k): {'sha256': v['asset_sha256'], 'file': v['asset'], 'repo': v['repo'], 'tag': v['tag']} for k, v in meta['sources'].items()}), 'export_summary': summary}
(out / 'engines-and-colours.json').write_text(json.dumps(eng, indent=1))
print(json.dumps(summary))
