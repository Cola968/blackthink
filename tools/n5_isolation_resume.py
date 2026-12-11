"""Fail-closed checkpoint identity for the existing N5 isolation audit."""
import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('stage1', 'output', 'engine', 'net_n4', 'net_b1'):
        p.add_argument(name, type=Path)
    p.add_argument('net_a3', nargs='?', type=Path)
    p.add_argument('--gap', type=int, default=150)
    p.add_argument('--limit', type=int, default=10**9)
    p.add_argument('--deep', action='store_true')
    p.add_argument('--games')
    a = p.parse_args(argv)
    if a.gap <= 0 or a.limit <= 0:
        p.error('--gap and --limit must be positive')
    if a.games is not None:
        a.games = set(a.games.split(','))
        if '' in a.games:
            p.error('--games must contain nonempty IDs')
    return a


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_identity(path):
    path = Path(path).resolve(strict=True)
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return {'path': str(path), 'sha256': h.hexdigest()}


def fingerprint(engine, nets, source, candidates, budgets, gap, deep, script):
    return {'schema': 1, 'engine': file_identity(engine),
            'nets': {name: file_identity(p) for name, p in nets.items()},
            'stage1_sha256': digest(source),
            'candidates_sha256': digest(json.dumps(candidates, sort_keys=True).encode()),
            'budgets': list(budgets), 'gap': gap, 'deep': deep,
            'script': file_identity(script), 'resume_helper': file_identity(__file__)}


def load_resume(path, identity, candidates):
    path = Path(path)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('run_identity') != identity:
        raise ValueError(f'{path}: legacy or incompatible checkpoint; use a new output path')
    rows = data.get('candidates')
    if not isinstance(rows, list) or len(rows) > len(candidates):
        raise ValueError('invalid checkpoint row count')
    done = {}
    required_budgets = {str(b) for b in identity['budgets']}
    for row, expected in zip(rows, candidates):
        if any(row.get(k) != expected[k] for k in ('game', 'ply', 'fen', 'played', 'build')):
            raise ValueError('checkpoint candidate mismatch')
        matrix = row.get('matrix', {})
        if set(matrix) != set(identity['nets']) or any(set(v) != required_budgets for v in matrix.values()):
            raise ValueError('incomplete checkpoint matrix')
        key = (row['game'], row['ply'])
        if key in done:
            raise ValueError('duplicate checkpoint candidate')
        done[key] = row
    return done


def save_checkpoint(path, identity, rows):
    path = Path(path)
    data = {'run_identity': identity, 'gap': identity['gap'],
            'budgets': identity['budgets'],
            'nets': {n: v['path'] for n, v in identity['nets'].items()},
            'candidates': rows}
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix=path.name + '.', suffix='.tmp', delete=False) as f:
            temp = Path(f.name)
            json.dump(data, f, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()
