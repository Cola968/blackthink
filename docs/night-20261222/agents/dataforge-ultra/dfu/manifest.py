"""Canonical manifests and checksums. No timestamps or absolute output paths inside, so two identical runs give identical bytes."""
import hashlib
import json
from pathlib import Path


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=True) + '\n'


def code_hashes():
    """Hashes of the dfu sources (newline-normalised)."""
    return {p.name: hashlib.sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
            for p in sorted(Path(__file__).parent.glob('*.py'))}


def write(path, obj):
    Path(path).write_bytes(canonical(obj).encode('ascii'))


def verify_pack(pack):
    pack = Path(pack)
    man = json.loads((pack / 'manifest.json').read_text())
    for f in man['files']:
        p = pack / f['file']
        if p.stat().st_size != 32 * f['rows'] or sha256_file(p) != f['sha256']:
            raise ValueError(f"pack verification failed: {f['file']}")
    return man
