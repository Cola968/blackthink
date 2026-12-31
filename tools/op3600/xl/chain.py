"""runs the teacher pilots one after another in the GPU lane; finished ones are skipped, a waiting job with priority (G4) goes first and the chain queues itself again. chain.py JOBFILE [PLAN]"""
import json, os, shutil, subprocess, sys, time
from pathlib import Path
X = Path(__file__).resolve().parent; C = X.parent; PLAN = json.load(open(sys.argv[2] if len(sys.argv) > 2 else X / 'plan.json')); name = sys.argv[1]
def again():   # the same job again, with its own plan
    t = C / 'queue/gpu' / (name + '.tmp'); j = C / 'jobs' / name; t.write_text((j if j.exists() else X / 'job.json').read_text())
    os.replace(t, C / 'queue/gpu' / name)
for p in PLAN['runs']:
    out = C / PLAN['out'] / p['name']
    if (out / 'result.json').exists() or (out / 'FAILED').exists(): continue
    c = [sys.executable, '-u', str(X / 'xl.py'), 'train', p['kind'], str(out), '--pack', str(C / PLAN['pack']), '--exam', *[str(C / e) for e in PLAN['exam']], *p['args']]; print(time.strftime('%d.%m. %H:%M'), 'START', p['name'], flush=True); rc = subprocess.run(c, cwd=C).returncode
    print(time.strftime('%d.%m. %H:%M'), 'END', p['name'], 'rc', rc, flush=True)
    if rc == 75: again(); sys.exit()
    if rc: out.mkdir(parents=True, exist_ok=True); (out / 'FAILED').write_text(str(rc))
print('all pilots done', flush=True)
