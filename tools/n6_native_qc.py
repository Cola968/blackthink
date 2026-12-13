#!/usr/bin/env python3
"""Quarantine QC/dedup for direct selfplay BTDATA1 blocks. Standard library only.
This is not a substitute for D1-D6 or independent replay parity.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import struct
import tempfile

RECORD = struct.Struct('<Q16shBBI')
BLOCK = re.compile(r'block-\d+$')
REASONS = {'checkmate','stalemate','insufficient','75','50','50claim','threefold','threefold-next','ply-limit'}

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def key(raw):
    return raw[:24] + raw[27:28]

def validate_record(raw):
    occ, nib, cp, wdl, stm, game = RECORD.unpack(raw)
    n = occ.bit_count()
    codes = [(nib[i//2] >> (4*(i%2))) & 15 for i in range(32)]
    if not (2 <= n <= 32 and all(c <= 11 for c in codes[:n]) and not any(codes[n:])
            and codes[:n].count(5) == codes[:n].count(11) == 1
            and -1000 <= cp <= 1000 and wdl in (0, 1, 2) and stm in (0, 1)):
        raise ValueError(f'invalid record in game {game}')
    return game, stm, wdl

def expected_split(seed, game, percent):
    return int.from_bytes(hashlib.sha256(f'{seed}:split:{game}'.encode()).digest()[:8], 'big') % 100 < percent

def run(roots, out, excludes, seed, percent):
    if out.exists() or not 0 < percent < 100:
        raise ValueError('output exists or invalid split')
    blocks = sorted(p for root in roots for p in root.iterdir() if p.is_dir() and BLOCK.fullmatch(p.name))
    if not blocks or len(set(p.resolve() for p in blocks)) != len(blocks):
        raise ValueError('no blocks or repeated block path')
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix='.n6-qc-') as tmp:
        tmp = Path(tmp); dest = tmp/'pack'; dest.mkdir()
        db = sqlite3.connect(tmp/'exact.sqlite')
        try:
            db.executescript('PRAGMA cache_size=-32768; CREATE TABLE seen(k BLOB PRIMARY KEY) WITHOUT ROWID; CREATE TABLE games(id INTEGER PRIMARY KEY);')
            # Text file with complete 25-byte network keys as hex, one per line.
            with excludes.open() as f:
                for line in f:
                    if not line.strip(): continue
                    k = bytes.fromhex(line.strip())
                    if len(k) != 25: raise ValueError('bad exclusion key')
                    db.execute('INSERT OR IGNORE INTO seen VALUES (?)', (k,))
            for b in blocks:
                with (b/'games.tsv').open() as f:
                    previous = -1
                    for line in f:
                        g, split, winner, rows, reason = line.rstrip('\n').split('\t')
                        g, split, winner, rows = map(int,(g,split,winner,rows))
                        if not (previous < g <= 0xffffffff and split == expected_split(seed,g,percent)
                                and reason in REASONS and winner in (-2,-1,0,1) and rows >= 0 and (winner != -2 or rows == 0)
                                and (winner == -2) == (reason == 'ply-limit')
                                and (winner in (0,1)) == (reason == 'checkmate')):
                            raise ValueError(f'invalid ledger {b}: {line}')
                        db.execute('INSERT INTO games VALUES (?)',(g,)); previous = g
                    if previous < 0: raise ValueError(f'empty completed ledger {b}')
                db.commit()
            stats = {}; sources = []
            # Validation first, as in nnue_pack.py; same key never appears in both splits.
            for split, label in ((1,'validation'),(0,'train')):
                kept = dropped = 0
                with (dest/f'{label}.btd').open('wb') as target:
                    for b in blocks:
                        path = b/f'{label}.btd'; source_hash = hashlib.sha256()
                        with path.open('rb') as f, (b/'games.tsv').open() as ledger:
                            for line in ledger:
                                g, sp, winner, rows = map(int,line.split('\t')[:4])
                                if sp != split: continue
                                for _ in range(rows):
                                    raw = f.read(32)
                                    if len(raw) != 32: raise ValueError(f'truncated {path}')
                                    source_hash.update(raw)
                                    game, stm, wdl = validate_record(raw)
                                    if game != g or wdl != (1 if winner == -1 else 2 if stm == winner else 0):
                                        raise ValueError(f'game/WDL mismatch {path}')
                                    if db.execute('INSERT OR IGNORE INTO seen VALUES (?)',(key(raw),)).rowcount:
                                        target.write(raw); kept += 1
                                    else: dropped += 1
                            if f.read(1): raise ValueError(f'extra rows {path}')
                        sources.append({'path':str(path),'sha256':source_hash.hexdigest()})
                        db.commit()
                stats[label] = {'rows':kept,'excluded_or_duplicate':dropped,'sha256':sha(dest/f'{label}.btd')}
            manifest = {'status':'quarantine-not-D1-D6-approved','schema':'BTDATA1','seed':seed,'validation_percent':percent,
                        'games':db.execute('SELECT count(*) FROM games').fetchone()[0], 'excluded_keys_sha256':sha(excludes),
                        'sources':sources,'ledgers':[{'path':str(b/'games.tsv'),'sha256':sha(b/'games.tsv')} for b in blocks], 'splits':stats}
            (dest/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
            # Single owner per output; never direct consumers at staging folders.
            if out.exists(): raise ValueError('output already exists')
            dest.rename(out)
            return manifest
        finally:
            db.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,action='append',required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--exclude-keys',type=Path,required=True)
    p.add_argument('--seed',type=int,default=0)
    p.add_argument('--validation-percent',type=int,default=10)
    a=p.parse_args(); print(json.dumps(run(a.root,a.out,a.exclude_keys,a.seed,a.validation_percent),indent=2))

if __name__ == '__main__': main()
