"""Build the Gen13 c0 provenance table from auto/state.json and pack manifests (read-only)."""
import json, hashlib, sys, ast
from pathlib import Path
R = Path(sys.argv[1]); s = json.load(open(R / 'auto/state.json'))
def sha(p):
    p = Path(p)
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.is_file() else 'n/a'
out = ['| Gen | teacher (own net) | seed | variant | train rows | val rows | pack manifest sha256[:16] | winner |', '|---|---|---|---|---|---|---|---|']
for k, g in sorted(s['gens'].items(), key=lambda x: int(x[0])):
    if int(k) < 5 or int(k) > 13: continue
    d = g.get('data', {}); pk = Path(str(g.get('pack', ''))) / 'manifest.json'
    win = [n for n, c in g.get('cands', {}).items() if str(c.get('final', '')).startswith('PROMOTED')]
    out.append(f"| {k} | {g.get('teacher_name')} | {g.get('seed')} | {g.get('variant')} | {d.get('train_rows','?')} | {d.get('val_rows','?')} | {sha(pk)} | {', '.join(win) or '-'} |")
g13 = s['gens']['13']; pools = g13.get('pools'); 
print('\n'.join(out)); print(); print('gen13 train pools (prev 4):'); print(str(pools)[:900].replace('C:\\\\Users\\\\astad\\\\Documents\\\\Codex\\\\2026-12-06\\\\du-bist-f-r-unabh-ngige\\\\work\\\\gen2-run\\\\', ''))
