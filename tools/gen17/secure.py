#!/usr/bin/env python3
"""Bundle one trained net for the private nets branch and prove it can be restored. usage: secure.py WORK NAME-sSEED OUT_DIR TOOLS_COMMIT
Copies .bnn, full checkpoint.pt (weights + AdamW state + config + step), recipe, pack manifest, metrics, match results; writes the UCI profile,
RESTORE.md and SHA256SUMS; then reloads the COPIED checkpoint, exports it again and requires the identical BNN payload. RESEARCH_ONLY."""
import hashlib, json, shutil, sys
from pathlib import Path
import torch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nnue_export as X  # noqa: E402
work, tag, out, commit = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]) / sys.argv[2], sys.argv[4]
arm, seed = tag.rsplit('-s', 1); run = work / 'runs' / tag; out.mkdir(parents=True, exist_ok=True)
used = 'checkpoint.pt'
if not (run / 'checkpoint.pt').exists():   # net made from another run's epochs (earlier epoch, EMA, average): keep the parent's full state too
    parent, kind = arm.rsplit('-', 1); run = work / 'runs' / f'{parent}-s{seed}'; arm = parent
    used = 'ema-last.pt' if kind == 'ema' else f'epoch-{int(kind[1:]):02d}.pt' if kind[0] == 'e' else f'avg-{tag.rsplit("-s", 1)[0]}.pt'
    shutil.copy2(run / used, out / 'net-checkpoint.pt'); shutil.copy2(work / 'nets' / f'{tag}.json', out / 'export.json')
for src, dst in ((work / 'nets' / f'{tag}.bnn', 'net.bnn'), (work / 'nets' / f'{tag}.json', 'export.json'), (run / 'checkpoint.pt', 'checkpoint.pt'), (run / 'config.json', 'config.json'),
                 (run / 'metrics.jsonl', 'metrics.jsonl'), (work / 'packs' / arm / 'manifest.json', 'data-manifest.json'), (work / 'packs' / arm / 'audit.json', 'data-audit.json')):
    shutil.copy2(src, out / dst)
matches = [json.loads(s.read_text()) if s.suffix == '.json' else None for s in work.glob('summary-*.json')]
(out / 'results.json').write_text(json.dumps([m for x in matches if x for m in x.get('matches', []) if m['cand'] == arm], indent=1))
c = torch.load(out / 'checkpoint.pt', map_location='cpu', weights_only=True)
if 'optimizer' not in c: raise SystemExit('checkpoint has no optimizer state')
cfg = c.get('config') or json.loads((out / 'config.json').read_text()); m = c['model'] if used == 'checkpoint.pt' else torch.load(out / 'net-checkpoint.pt', map_location='cpu', weights_only=True)['model']; q = X.quantise(m, cfg.get('bucket_scheme', 0))
if X.payload_of(q) != (out / 'net.bnn').read_bytes()[128:]: raise SystemExit('RESTORE CHECK FAILED: checkpoint does not reproduce the net')
(out / 'uci-profile.txt').write_text('\n'.join(f'setoption name {o} value {v}' for o, v in (x.split('=') for x in 'EvalFile=net.bnn Hash=64 Threads=1 PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1'.split())) + '\n')
own = '/elite/t/' in (out / 'data-manifest.json').read_text()
teacher = 'own labels (Blackthink MAX-A2 search with Gen13, tools/gen17/own_label.py); no external engine.' if own else 'see data-manifest.json (not determined automatically).'
(out / 'RESTORE.md').write_text(f'''# {tag} (RESEARCH_ONLY, no champion)
Play: Blackthink MAX-A2 sources (39f631be or claude/max-b-20261224), send uci-profile.txt.
Continue training: tools/nnue_train.py with the settings of config.json and --init-checkpoint checkpoint.pt (add --load-init-optimizer to keep the AdamW state).
Tools commit: {commit}. Seed {seed}. Teacher: {teacher}
Checked at backup time: this checkpoint.pt exports to exactly the payload of net.bnn.
''')
(out / 'SHA256SUMS').write_text(''.join(f'{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in sorted(out.iterdir()) if f.name != 'SHA256SUMS'))
print('secured and restore-checked', tag)
