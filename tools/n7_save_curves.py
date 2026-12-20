"""Archive training curves (per-epoch val_loss from logs) of Gen13 c0, Gen14 c0 and Gen14 Mirror (+configs) into gen2-run/n7/curves/ with a combined CSV."""
import re, json, shutil, csv
from pathlib import Path
R = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run'); O = R / 'n7/curves'; O.mkdir(exist_ok=True)
srcs = {'gen13c0': [R / 'auto-train-h512-a13c0.log'], 'gen14c0': [R / 'auto-train-h512-a14c0.log'], 'gen14mirror': [R / 'n7/train-g14m.log']}
rows = []
for name, logs in srcs.items():
    for lg in logs:
        if not lg.exists(): continue
        shutil.copy(lg, O / f'{name}.train.log')
        for m in re.finditer(r'epoch (\d+)/(\d+): val_loss ([\d.]+) \(step (\d+), (\d+) s\)', lg.read_text(errors='replace')): rows.append((name, int(m[1]), float(m[3]), int(m[4]), int(m[5])))
    for d in (R / ('h512-' + {'gen13c0': 'a13c0', 'gen14c0': 'a14c0', 'gen14mirror': 'n7a-g14m'}[name]),):
        for f in ('config.json', 'metrics.jsonl'):
            if (d / f).exists(): shutil.copy(d / f, O / f'{name}.{f}')
with open(O / 'val_loss_per_epoch.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['run', 'epoch', 'val_loss', 'step', 'epoch_seconds']); w.writerows(rows)
print(len(rows), 'epoch rows')
