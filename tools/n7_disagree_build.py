"""Builds the pilot packs: copies the Gen14 pool (pack-auto-14-train-p4) to ...-D and ...-R and replaces ONLY the score field (bytes 24-25) of the selected rows by the relabelled score (mate results: original kept).
Row count, row order, all other fields, validation files untouched; manifest sha256 of changed files recomputed. Verified by T.load_split (checksums) and by a byte-diff count."""
import hashlib, json, shutil, sys
import numpy as np
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; P = R / 'n7/pilot'; POOL = R / 'pack-auto-14-train-p4'; sys.path.insert(0, str(W / 'bt-nr/tools'))
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def build(name):
    dst = R / f'pack-auto-14-train-p4-{name}'
    if dst.exists(): print(name, 'exists, skip'); return
    shutil.copytree(POOL, dst); idx = np.load(P / f'sel_{name}.npy'); res = np.concatenate([np.load(f) for f in sorted((P / f'relabel_{name}').glob('c*.npy'))]); assert len(res) == len(idx)
    sizes = [(POOL / f'p{i}-train.btd').stat().st_size // 32 for i in range(5)]; cum = np.cumsum([0] + sizes); fi = np.searchsorted(cum, idx, side='right') - 1; changed = 0
    for f in range(5):
        m = fi == f
        if not m.any(): continue
        mm = np.memmap(dst / f'p{f}-train.btd', dtype=np.uint8, mode='r+').reshape(-1, 32); loc = idx[m] - cum[f]; r = res[m]; use = r[:, 1] == 0; sc = np.clip(r[use, 0], -32767, 32767).astype('<i2')
        mm[loc[use], 24] = (sc.view('<u2') & 0xFF).astype(np.uint8); mm[loc[use], 25] = (sc.view('<u2') >> 8).astype(np.uint8); mm.flush(); del mm; changed += int(use.sum())
    man = json.loads((dst / 'manifest.json').read_text())
    for e in man['files']:
        if e['split'] == 'train': e['sha256'] = sha(dst / e['file'])
    man['pilot'] = {'arm': name, 'based_on': str(POOL), 'rows_relabelled': changed, 'seed': 20261221}; (dst / 'manifest.json').write_text(json.dumps(man, indent=1))
    import nnue_train as T
    a = T.load_split(POOL, 'train'); b = T.load_split(dst, 'train'); diff = np.flatnonzero((a != b).any(1)); assert len(diff) <= changed and set(np.flatnonzero((a != b).any(0)).tolist()) <= {24, 25}
    print(name, 'rows changed in file:', len(diff), 'relabelled applied:', changed)
if __name__ == '__main__':
    for n in ('D', 'R'): build(n)
