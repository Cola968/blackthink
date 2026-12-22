#!/usr/bin/env python3
"""Archive the raw data of the night calibration Mirror AVG3 (2026-12-21/22) into a ZIP with SHA-256 manifest.
Originals are only read. No binaries/nets (their hashes are in identity.json). Local paths / user names are redacted in the copies;
the manifest records the SHA-256 of both the original and the archived bytes. Aborts if a secret-like pattern is found."""
import getpass, hashlib, io, json, re, socket, sys, zipfile
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); D = W / 'gen2-run/calib-mirror-20261221'
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
SKIP_SUFFIX = {'.exe', '.bnn', '.dll', '.pt', '.pyc'}; SKIP_NAME = {'supervisor.lock', 'supervisor.pid', 'heartbeat', 'revert.ps1'}
SECRET = re.compile(r'lip_[A-Za-z0-9]{10,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|'
                    r'(?i:authorization:|bearer\s+[A-Za-z0-9._-]{20,}|password\s*[=:]|api[_-]?key\s*[=:]|token\s*[=:])|[\w.+-]+@[\w-]+\.[A-Za-z]{2,}')
user = getpass.getuser(); host = socket.gethostname()
def redact(t):
    for root in (str(W), str(W).replace('\\', '\\\\'), str(W).replace('\\', '/')): t = re.sub(re.escape(root), '<WORK>', t, flags=re.I)
    t = re.sub(r'([A-Za-z]:(?:\\\\|\\|/)Users(?:\\\\|\\|/))[^\\/"\'\s]+', r'\1<user>', t)
    for s in (user, host): t = re.sub(r'(?<![A-Za-z0-9])' + re.escape(s) + r'(?![A-Za-z0-9])', '<redacted>', t, flags=re.I)
    return t
files = [p for p in sorted(D.rglob('*')) if p.is_file() and p.suffix.lower() not in SKIP_SUFFIX and p.name not in SKIP_NAME and 'backup' not in p.relative_to(D).parts]
entries, hits, redacted = [], [], []
payload = {}
for p in files:
    rel = p.relative_to(D).as_posix(); raw = p.read_bytes()
    try: text = raw.decode('utf-8')
    except UnicodeDecodeError: text = raw.decode('cp1252', errors='replace')
    for m in SECRET.finditer(text): hits.append((rel, m.group(0)[:12] + '...'))
    new = redact(text); data = raw if new == text else new.encode('utf-8')
    if new != text: redacted.append(rel)
    payload[rel] = data; entries.append({'file': rel, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'sha256_original': hashlib.sha256(raw).hexdigest()})
if hits: print('ABORT secret-like matches:', hits[:20]); sys.exit(2)
left = [r for r, d in payload.items() if re.search(re.escape(user).encode(), d, re.I)]
if left: print('ABORT user name still present:', left); sys.exit(3)
readme = ('# Night calibration Mirror AVG3, 2026-12-21/22 - raw data\n\n'
          'HOLDOUT: these games and openings are independent evaluation data. Do NOT use them for training, data generation, relabelling or direct tuning.\n\n'
          'Conditions: TC 10+0.1, 1 thread, Hash 64, 2 concurrent games. Evaluation: docs/V0.7/CALIB-MIRROR-AVG3-2026-12-22.md on branch claude/n6-nnue-repair.\n'
          'Local paths and user names are redacted in the copies (see MANIFEST.json: redacted_files). No binaries or nets included.\n')
manifest = json.dumps({'created_from': 'gen2-run/calib-mirror-20261221', 'holdout': True, 'redacted_files': redacted, 'files': entries}, indent=1)
zp = out / 'calib-mirror-20261221-raw.zip'
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for rel, data in payload.items(): z.writestr(rel, data)
    z.writestr('MANIFEST.json', manifest); z.writestr('HOLDOUT-README.md', readme)
with zipfile.ZipFile(zp) as z:
    assert z.testzip() is None
    for e in entries: assert hashlib.sha256(z.read(e['file'])).hexdigest() == e['sha256'], e['file']
(out / 'MANIFEST.json').write_text(manifest, encoding='utf-8'); (out / 'README.md').write_text(readme, encoding='utf-8')
(out / 'SHA256SUMS').write_text(f"{hashlib.sha256(zp.read_bytes()).hexdigest()}  {zp.name}\n", encoding='ascii', newline='\n')
(out / '.gitattributes').write_text('* -text\n*.zip binary\n', encoding='ascii', newline='\n')
print(f'files {len(entries)}, redacted {len(redacted)}, zip {zp.stat().st_size} bytes')
