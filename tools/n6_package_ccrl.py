#!/usr/bin/env python3
"""Reproducible packaging of the Blackthink 0.6.0 staging folder with an explicit allow-list and full hash verification.
  --stage : build gen2-run/release-staging/blackthink-0.6.0/ from (a) the two frozen binaries (hash-checked against the constants below) and (b) the documents in bt-nr/release/0.6.0; writes SHA256SUMS.txt
  --verify: re-hash the staging folder against SHA256SUMS.txt and the allow-list (exactly these files, nothing else)
  --zip   : create blackthink-0.6.0.zip (deterministic: sorted entries, fixed timestamps) - ONLY if gen2-run/release-staging/OWNER_APPROVAL.txt exists (written by the owner, never by this tool) and --verify passes.
Nothing is published or sent anywhere. Internal files, data, credentials, sources are never included: only the ALLOW names below."""
import argparse, hashlib, os, shutil, sys, zipfile
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; DOCS = W / 'bt-nr' / 'release' / '0.6.0'
PKG = R / 'release-test' / 'pkg-a11w'; OUT = R / 'release-staging' / 'blackthink-0.6.0'
import json
FROZEN = json.loads((R / 'release-test' / 'frozen.json').read_text(encoding='utf-8'))   # written ONLY by n6_release_finalize.py after build/equality/prematch passed
EXPECT = {'blackthink.exe': FROZEN['exe_sha256'], 'blackthink.bnn': FROZEN['net_sha256']}
VERSION = 'Blackthink 0.6.0'
DOC_ALLOW = ['README.md', 'INSTALL.md', 'CHANGELOG.md', 'LICENSE-TEST-DRAFT.txt', 'THIRD-PARTY-NOTICES.txt']
ALLOW = sorted(list(EXPECT) + DOC_ALLOW + ['SHA256SUMS.txt'])
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def stage():
    for n, h in EXPECT.items():
        if sha(PKG / n) != h: sys.exit(f'FAIL: {n} hash differs from the frozen value')
    shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True)
    for n in EXPECT: shutil.copyfile(PKG / n, OUT / n)
    for n in DOC_ALLOW:   # placeholders are filled from frozen.json; any other version/hash string is rejected below
        t = (DOCS / n).read_text(encoding='utf-8').replace('@EXE_SHA256@', FROZEN['exe_sha256']).replace('@NET_SHA256@', FROZEN['net_sha256']).replace('@SOURCE_COMMIT@', FROZEN['source_commit'])
        (OUT / n).write_text(t, encoding='utf-8', newline='\n')
    consistency()
    (OUT / 'SHA256SUMS.txt').write_text(''.join(f'{sha(OUT / n)} *{n}\n' for n in sorted(ALLOW) if n != 'SHA256SUMS.txt'), encoding='utf-8', newline='\n'); print('staged', OUT)
def consistency():
    import re
    bad = []
    for n in DOC_ALLOW:
        t = (OUT / n).read_text(encoding='utf-8')
        bad += [f'{n}: stale version {m}' for m in re.findall(r'Blackthink 0\.(?!6\.0)\d[\d.]*', t) if 'previously' not in t[max(0, t.find(m) - 80):t.find(m) + 80]]
        bad += [f'{n}: unknown 64-hex {h[:12]}' for h in re.findall(r'\b[0-9a-f]{64}\b', t) if h not in (FROZEN['exe_sha256'], FROZEN['net_sha256'])]
        if re.search(r'@[A-Z_]+@', t): bad.append(f'{n}: unfilled placeholder')
    if bad: sys.exit('FAIL consistency: ' + '; '.join(bad))
    print('consistency PASS (version strings, hashes, placeholders)')
def verify():
    have = sorted(p.name for p in OUT.iterdir()); ok = have == ALLOW
    if not ok: print('FAIL: file set differs', set(have) ^ set(ALLOW))
    for l in (OUT / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        h, n = l.split(' *', 1)
        if sha(OUT / n) != h: ok = False; print('FAIL hash', n)
    for n, h in EXPECT.items():
        if sha(OUT / n) != h: ok = False; print('FAIL frozen hash', n)
    print('VERIFY', 'PASS' if ok else 'FAIL'); return ok
def zipit():
    if not (R / 'release-staging' / 'OWNER_APPROVAL.txt').exists(): sys.exit('BLOCKED: no OWNER_APPROVAL.txt - not packaging')
    if not verify(): sys.exit('FAIL: verify')
    z = R / 'release-staging' / 'blackthink-0.6.0.zip'
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as f:
        for n in ALLOW:
            i = zipfile.ZipInfo(f'blackthink-0.6.0/{n}', (2026, 12, 20, 0, 0, 0)); i.compress_type = zipfile.ZIP_DEFLATED; f.writestr(i, (OUT / n).read_bytes())
    print('zip', z, sha(z))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--stage', action='store_true'); ap.add_argument('--verify', action='store_true'); ap.add_argument('--zip', action='store_true'); a = ap.parse_args()
    if a.stage: stage()
    if a.verify: sys.exit(0 if verify() else 1)
    if a.zip: zipit()
