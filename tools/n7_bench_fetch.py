#!/usr/bin/env python3
"""Owner 2026-12-22 world championship benchmark: download engines from their official release locations, record URL, SHA-256 and the
published digest (verified when there is one). usage: n7_bench_fetch.py    (idempotent; writes <dir>/manifest.json)"""
import hashlib, json, re, urllib.request, zipfile
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); D = W / 'ext-engines/bench-20261222'; UA = {'User-Agent': 'generic-client'}
S3 = 'https://stockfish.s3.amazonaws.com/'
def get(url): return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180).read()

def asset(repo, tags, pattern):
    """first release asset matching pattern in the first existing tag -> (tag, url, published digest or None)"""
    rel = []
    for page in (1, 2, 3): rel += json.loads(get(f'https://api.github.com/repos/{repo}/releases?per_page=100&page={page}'))
    for t in tags:
        for r in rel:
            if r['tag_name'].lower() == t.lower():
                for p in pattern:
                    for a in r['assets']:
                        if re.fullmatch(p, a['name'], re.I): return r['tag_name'], a['browser_download_url'], a.get('digest')
    raise LookupError(f'no asset for {tags} in {repo}; tags seen: ' + ', '.join(r['tag_name'] for r in rel)[:300])

WANT = {
    **{f'stockfish-{v}': ('url', f'{S3}stockfish-{v}-win.zip') for v in (6, 7, 8, 9, 11)},
    'stockfish-17': ('gh', 'official-stockfish/Stockfish', ['sf_17'], [r'stockfish-windows-x86-64-bmi2\.zip', r'stockfish-windows-x86-64-avx2\.zip']),
    'ethereal-12.75': ('gh', 'AndyGrant/Ethereal', ['v12.75'], [r'.*pext-avx2\.exe', r'.*popcnt-avx2\.exe']),
    'berserk-6': ('gh', 'jhonnold/berserk', ['6'], [r'.*avx2-pext\.exe']),
    'rubichess-2.1': ('gh', 'Matthies/RubiChess', ['2.1'], [r'Windows-stable-binaries-2\.1\.zip']),
    'obsidian-7.0': ('gh', 'gab8192/Obsidian', ['v7.0'], [r'.*avx2-bmi2\.exe']),
    'reckless-0.6.0': ('gh', 'codedeliveryservice/Reckless', ['v0.6.0'], [r'.*win-v3\.exe']),
    'plentychess': ('gh', 'Yoshie2000/PlentyChess', ['b-v0.3.0', 'v0.3.0', '0.3.0', 'b-v1.0.0', 'v1.0.0', 'b-v2.0.0', 'b-v3.0.1'], [r'.*windows.*bmi2\.exe', r'.*bmi2.*\.exe', r'.*avx2.*\.exe']),
    'arasan': ('gh', 'jdart1/arasan-chess', ['v25.0', 'v25.1', 'v25.2', 'v25.3', 'v26.0'], [r'arasan64.*(?<!installer)\.exe', r'arasan.*\.zip']),
    'alexandria-3.5': ('gh', 'PGG106/Alexandria', ['v3.5', 'v3.5.0', '3.5', '3.5.0', 'v4.0', 'v4.0.0'], [r'.*bmi2.*\.exe', r'.*avx2.*\.exe', r'.*\.exe']),
    'src-stockfish-12': ('url', 'https://github.com/official-stockfish/Stockfish/archive/refs/tags/sf_12.zip'),
    'src-stockfish-15': ('url', 'https://github.com/official-stockfish/Stockfish/archive/refs/tags/sf_15.zip'),
    'net-sf12': ('url', 'https://tests.stockfishchess.org/api/nn/nn-82215d0fd0df.nnue'),
    'net-sf15': ('url', 'https://tests.stockfishchess.org/api/nn/nn-6877cd24400e.nnue'),
}

def main():
    D.mkdir(parents=True, exist_ok=True); mf = D / 'manifest.json'; M = json.loads(mf.read_text()) if mf.exists() else {}
    for name, spec in WANT.items():
        if M.get(name, {}).get('ok'): continue
        try:
            if spec[0] == 'gh': tag, url, digest = asset(*spec[1:])
            else: tag, url, digest = None, spec[1], None
            data = get(url); sha = hashlib.sha256(data).hexdigest()
            if digest and digest != f'sha256:{sha}': raise ValueError('published digest does not match')
            fn = url.rsplit('/', 1)[1]
            if name.startswith('net-') and not sha.startswith(fn[3:15]): raise ValueError('network hash does not match its name')
            if data[:2] not in (b'MZ', b'PK') and not name.startswith('net-'): raise ValueError('not an executable or zip')
            d = D / name; d.mkdir(exist_ok=True); (d / fn).write_bytes(data)
            if data[:2] == b'PK':
                with zipfile.ZipFile(d / fn) as z: z.extractall(d / 'x')
            M[name] = dict(ok=True, tag=tag, url=url, file=fn, sha256=sha, size=len(data),
                           check='published digest verified' if digest else 'hash in network name verified' if name.startswith('net-') else 'no published checksum')
        except Exception as e:
            M[name] = dict(ok=False, error=f'{type(e).__name__}: {e}'[:400])
        mf.write_text(json.dumps(M, indent=1))
        print(name, M[name].get('tag'), M[name].get('check') or M[name].get('error'), flush=True)

if __name__ == '__main__':
    main()
