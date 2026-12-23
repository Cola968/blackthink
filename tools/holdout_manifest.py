#!/usr/bin/env python3
"""Holdout exclusion manifest (issue #57): build it from committed holdout data, and filter BTDATA1 packs with it.

Identity of a position = what the net sees (piece placement + side to move; castling, en passant and clocks ignored),
made canonical over four symmetries: identity, colour flip (ranks flipped, colours and side swapped; identical net input),
horizontal file mirror (identical for BT-A3, conservative for A1/A2), and both.
  key25  = u64 occupancy (LE) | 16 bytes piece nibbles (ascending squares, low first; colour*6+type) | side   (BTDATA1 layout)
  canon  = min(key25 of the four variants);  digest = first 8 bytes of SHA-256(canon), read as little-endian u64

  build    --repo . --out docs/holdout/<date>                      (reads git objects only, extracts nothing to disk)
  filter   --manifest DIR --in shard.btd --out clean.btd [--tier A|AB] [--report r.json]
  emit-hex --manifest DIR ...  is not possible from digests; use  build --hex FILE  for the tools/n6_native_qc.py format
Run with  python3 -I  . Needs numpy and (build only) python-chess 1.11.2."""
import argparse, gzip, hashlib, io, json, re, subprocess, sys, zipfile
from pathlib import Path
import numpy as np

VERSION = 'bt-canon-1'
EMPTY = 12
START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
CALIB = 'origin/claude/analysis-calib-mirror-20261222'
NIGHTCAL = 'origin/analysis/night-calibration-20261220'
NNR = 'origin/claude/n6-nnue-repair'
FEN_RE = re.compile(r'((?:[pnbrqkPNBRQK1-8]{1,8}/){7}[pnbrqkPNBRQK1-8]{1,8}) ([wb])(?: (?:-|[KQkqA-Ha-h]{1,4}) (?:-|[a-h][36])(?: \d+ \d+)?)?')
UCI_RE = re.compile(r'^[a-h][1-8][a-h][1-8][qrbn]?$')

# tier, ref, path, kind.  Tier A = declared holdout / frozen suites (mandatory).  Tier B = diagnostic and external-benchmark
# material that was used to judge candidates (recommended).
SOURCES = [
    ('A', CALIB, 'analysis/calib-mirror-20261221/calib-mirror-20261221-raw.zip', 'zip'),
    ('A', CALIB, 'analysis/night-20261222/night-20261222-raw.zip', 'zip'),
    ('A', CALIB, 'analysis/night-20261222/BENCHMARK-PARTIEN.pgn', 'file'),
    ('A', CALIB, 'analysis/h768-20261223/h768-raw.zip', 'zip'),
    ('A', NIGHTCAL, 'analysis/night-calibration-20261220/', 'tree'),
    ('A', NNR, 'tests/data/n51_prospective_515.csv', 'file'),
    ('A', NNR, 'tests/data/n5_recovery_504.csv', 'file'),
    ('A', NNR, 'tests/data/n5-recovery-504.csv', 'file'),
    ('A', NNR, 'tests/data/n5-critical.txt', 'file'),
    ('B', NNR, 'docs/V0.5/artifacts/n6-a8f-games/', 'tree'),
    ('B', NNR, 'docs/V0.5/artifacts/n6-a8f-analysis/', 'tree'),
    ('B', NNR, 'docs/V0.5/artifacts/n6-tm-tests/', 'tree'),
    # n6-midgame-themes is not a source: aggregates and move lists without positions; its games are n6-a8f-games (checked 2026-12-23)
    ('B', NNR, 'docs/V0.5/artifacts/n6-personality/a8f-top10-games.pgn', 'file'),
    # docs/V0.5/night/blunder-pilot is not a source: its cases are game ids of the night calibration (tier A), no position files
    ('B', NNR, 'tests/data/n6-soft-pilot-fresh-games.tsv', 'file'),
    ('B', NNR, 'tests/data/n6-soft-pilot-games.tsv', 'file'),
    ('B', 'origin/codex/n4-supervisor-repair', 'tests/data/n5_lichess_regression.json', 'file'),
    ('B', 'origin/codex/n4-supervisor-repair', 'tests/data/n5_blunder_db.json', 'file'),
]
# Known protected sets that are NOT on GitHub. The manifest does not cover them.
MISSING = [
    {'name': 'sealed_human_holdout_600.csv', 'where': 'n51-night-2026-12-12/n6pilot/nnue-repair (owner PC)', 'sha256_prefix_recorded': 'docs/V0.5/artifacts/n6-nnue-repair/SHA256SUMS.txt'},
    {'name': 'exclude-keys.hex (historic exclusion list used by n6_native_qc; 103,790 keys per PAWN-BREAK-SAMPLER-AND-PROBE.md)', 'where': 'gen2-run (owner PC)'},
    {'name': 'positions512.csv (frozen suite named in pack25m-suite-scan.json)', 'where': 'owner PC'},
    {'name': 'sealed label measurement set n7/label-quality/set.npy', 'where': 'gen2-run (owner PC)'},
    {'name': 'independent test set of 2026-12-23 (unfinished)', 'where': 'owner PC'},
    {'name': 'opening files gen2-run/n7/openings-*.txt that no committed match used', 'where': 'owner PC'},
    {'name': 'Gen16 / R0 / R3 release and SPRT game files not uploaded', 'where': 'owner PC'},
    {'name': 'any uncommitted or local-branch evaluation data', 'where': 'owner PC (unknown)'},
]


# ---------------------------------------------------------------- keys (one implementation for FENs and records)
def keys25(b, stm):
    """(n,64) board codes (12 = empty, a1 = 0) + side -> (n,25) key bytes"""
    n = len(b); occ = b != EMPTY
    out = np.zeros((n, 25), np.uint8)
    out[:, :8] = np.packbits(occ, axis=1, bitorder='little')
    rank = np.cumsum(occ, axis=1) - 1
    rows, sq = np.nonzero(occ)
    r = rank[rows, sq]; code = b[rows, sq]
    if len(r) and r.max() > 31:
        raise ValueError('more than 32 pieces')
    nib = np.zeros((n, 32), np.uint8)
    nib[rows, r] = code
    out[:, 8:24] = nib[:, 0::2] | (nib[:, 1::2] << 4)
    out[:, 24] = stm
    return out


_SWAP = np.array([6, 7, 8, 9, 10, 11, 0, 1, 2, 3, 4, 5, 12], np.uint8)


def variants(b, stm):
    sq = b.reshape(-1, 8, 8)
    flip = _SWAP[sq[:, ::-1, :].reshape(-1, 64)]
    yield b, stm
    yield flip, 1 - stm
    yield sq[:, :, ::-1].reshape(-1, 64), stm
    yield _SWAP[sq[:, ::-1, ::-1].reshape(-1, 64)], 1 - stm


def canon_digests(b, stm):
    ks = [keys25(x, s).tobytes() for x, s in variants(b, stm)]
    out = np.empty(len(b), np.uint64)
    for i in range(len(b)):
        c = min(k[25 * i:25 * i + 25] for k in ks)
        out[i] = int.from_bytes(hashlib.sha256(c).digest()[:8], 'little')
    return out


def record_boards(a):
    """BTDATA1 (n,32) -> board codes, side"""
    bits = np.unpackbits(a[:, :8], axis=1, bitorder='little').astype(bool)
    if len(a) and bits.sum(1).max() > 32:
        raise ValueError('corrupt record: more than 32 pieces')
    nib = np.empty((len(a), 32), np.uint8)
    nib[:, 0::2] = a[:, 8:24] & 15; nib[:, 1::2] = a[:, 8:24] >> 4
    idx = np.clip(np.cumsum(bits, axis=1) - 1, 0, 31)
    b = np.where(bits, np.take_along_axis(nib, idx, axis=1), EMPTY).astype(np.uint8)
    if len(a) and (b.max() > EMPTY or (b[bits] >= EMPTY).any() or (a[:, 27] > 1).any()):
        raise ValueError('corrupt record')
    return b, a[:, 27]


def fen_board(placement, side):
    b = np.full(64, EMPTY, np.uint8)
    ranks = placement.split('/')
    for r, row in zip(range(7, -1, -1), ranks):
        f = 0
        for c in row:
            if c.isdigit():
                f += int(c)
            else:
                b[8 * r + f] = 'PNBRQKpnbrqk'.index(c); f += 1
        if f != 8:
            raise ValueError('bad FEN rank: ' + placement)
    return b, 0 if side == 'w' else 1


# ---------------------------------------------------------------- build
class Acc:
    """collects positions (as 'placement side' strings) and games of one tier"""
    def __init__(self):
        self.pos, self.games, self.opening_ends = set(), set(), set()

    def add(self, board):
        self.pos.add(board.board_fen() + (' w' if board.turn else ' b'))


def game_hash(moves):
    return hashlib.sha256((START + '\n' + ' '.join(moves)).encode()).hexdigest()


def add_line(acc, start_fen, moves, is_opening):
    import chess
    b = chess.Board(start_fen or START); acc.add(b)
    for m in moves:
        m = chess.Move.from_uci(m) if isinstance(m, str) else m
        if m not in b.legal_moves:
            raise ValueError(f'illegal move {m} in {b.fen()}')
        b.push(m); acc.add(b)
    if is_opening:
        acc.opening_ends.add(b.board_fen() + (' w' if b.turn else ' b'))


def add_pgn(acc, text, seen):
    import chess.pgn
    f = io.StringIO(text)
    while True:
        g = chess.pgn.read_game(f)
        if g is None:
            return
        if g.errors:
            raise ValueError(f'PGN parse error: {g.errors[:2]}')
        moves = [m.uci() for m in g.mainline_moves()]
        fen = g.headers.get('FEN', START)
        key = (fen, ' '.join(moves))
        if key in seen:
            continue
        seen.add(key)
        acc.games.add(game_hash(moves) if fen == START else hashlib.sha256((fen + '\n' + ' '.join(moves)).encode()).hexdigest())
        add_line(acc, fen, moves, False)


def add_text(acc, name, data, seen, stats):
    """dispatch by content; returns nothing, counts in stats"""
    if name.endswith('.gz'):
        data, name = gzip.decompress(data), name[:-3]
    ext = name.rsplit('.', 1)[-1].lower()
    if ext not in ('pgn', 'jsonl', 'json', 'csv', 'txt', 'tsv', 'md', 'epd', 'fen'):
        return
    text = data.decode('utf-8-sig', errors='strict')
    if ext == 'pgn':
        add_pgn(acc, text, seen); stats['pgn'] += 1
        return
    if ext == 'jsonl':
        for line in text.splitlines():
            if '"pgn"' not in line:
                continue
            pg = json.loads(line).get('pgn')
            for p in ([pg] if isinstance(pg, str) else pg or []):
                if isinstance(p, str) and p.lstrip().startswith('['):
                    add_pgn(acc, p, seen); stats['jsonl_pgn'] += 1
    for place, side in FEN_RE.findall(text):
        acc.pos.add(place + ' ' + side); stats['fen'] += 1
    base = name.rsplit('/', 1)[-1].lower()
    openings = ext == 'txt' and base.startswith(('open', 'fixed', 'tc', 'stab'))
    if openings or ext == 'tsv' or base == 'n5-critical.txt':
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            fen, tail = START, line
            if '|' in line:
                fen, tail = (x.strip() for x in line.split('|', 1))
            elif ext == 'tsv':
                tail = line.split('\t')[-1]
            moves = tail.split()
            if moves and all(UCI_RE.match(m) for m in moves):
                add_line(acc, fen, moves, openings); stats['lines'] += 1
            elif openings:
                raise ValueError(f'unreadable opening line in {name}: {line[:80]}')


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], check=True, capture_output=True).stdout


def build(a):
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    accs = {'A': Acc(), 'B': Acc()}; report = []
    seen = {'A': set(), 'B': set()}
    for tier, ref, path, kind in SOURCES:
        acc = accs[tier]; stats = dict.fromkeys(('pgn', 'jsonl_pgn', 'fen', 'lines'), 0)
        before = len(acc.pos)
        commit = git(a.repo, 'rev-parse', ref).decode().strip()
        files = []
        if kind == 'tree':
            names = git(a.repo, 'ls-tree', '-r', '--name-only', ref, path).decode().split('\n')
            files = [(n, git(a.repo, 'show', f'{ref}:{n}')) for n in names if n and not n.endswith(('.py', '.md', '.svg'))]
            blob = git(a.repo, 'rev-parse', f'{ref}:{path.rstrip("/")}').decode().strip()
        else:
            data = git(a.repo, 'show', f'{ref}:{path}')
            blob = git(a.repo, 'rev-parse', f'{ref}:{path}').decode().strip()
            if kind == 'zip':
                z = zipfile.ZipFile(io.BytesIO(data))
                files = [(i.filename, z.read(i)) for i in z.infolist() if not i.is_dir() and not i.filename.endswith(('.py', '.md', '.svg'))]
            else:
                files = [(path, data)]
        for name, data in files:
            add_text(acc, name, data, seen[tier], stats)
        if not any(stats.values()):
            raise SystemExit(f'source yielded nothing: {ref}:{path}')
        report.append(dict(tier=tier, ref=ref, commit=commit, path=path, git_object=blob, files=len(files), new_distinct_boards=len(acc.pos) - before, **stats))
        print(f'{tier} {path}: files {len(files)} {stats} +{len(acc.pos) - before}', flush=True)

    manifest = dict(version=VERSION, digest='first 8 bytes of SHA-256(canonical key25), little-endian u64, file sorted ascending',
                    symmetries=['identity', 'colour flip', 'file mirror', 'colour flip + file mirror'],
                    ignored_state=['castling rights', 'en passant', 'halfmove clock', 'fullmove number'],
                    coverage='PARTIAL: only committed data; see missing_local_holdouts', sources=report,
                    missing_local_holdouts=MISSING, tiers={})
    hex_lines = set()
    for tier, acc in accs.items():
        items = sorted(acc.pos)
        boards = [fen_board(*s.split()) for s in items]
        b = np.stack([x[0] for x in boards]); stm = np.array([x[1] for x in boards], np.uint8)
        digests = np.unique(canon_digests(b, stm))
        ends = [fen_board(*s.split()) for s in sorted(acc.opening_ends)]
        end_d = np.unique(canon_digests(np.stack([x[0] for x in ends]), np.array([x[1] for x in ends], np.uint8))) if ends else np.empty(0, np.uint64)
        files = {f'tier{tier}-positions.u64': digests.astype('<u8').tobytes(), f'tier{tier}-opening-ends.u64': end_d.astype('<u8').tobytes(),
                 f'tier{tier}-games.sha256': ''.join(g + '\n' for g in sorted(acc.games)).encode()}
        for n, d in files.items():
            (out / n).write_bytes(d)
        manifest['tiers'][tier] = dict(distinct_boards=len(items), canonical_positions=len(digests), opening_end_positions=len(end_d),
                                       games=len(acc.games), files={n: hashlib.sha256(d).hexdigest() for n, d in files.items()})
        if a.hex:
            for x, s in variants(b, stm):
                k = keys25(x, s).tobytes()
                hex_lines.update(k[i:i + 25].hex() for i in range(0, len(k), 25))
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=1) + '\n')
    if a.hex:
        Path(a.hex).write_text(''.join(h + '\n' for h in sorted(hex_lines)))
        print('hex keys (all four variants, tiers A+B):', len(hex_lines))
    print(json.dumps(manifest['tiers'], indent=1))


# ---------------------------------------------------------------- filter
def load(mdir, tiers):
    m = json.loads((Path(mdir) / 'manifest.json').read_text())
    if m['version'] != VERSION:
        raise SystemExit(f'manifest version {m["version"]} != {VERSION}')
    parts = []
    for t in tiers:
        name = f'tier{t}-positions.u64'
        d = (Path(mdir) / name).read_bytes()
        if hashlib.sha256(d).hexdigest() != m['tiers'][t]['files'][name]:
            raise SystemExit('manifest file hash mismatch: ' + name)
        parts.append(np.frombuffer(d, '<u8'))
    return np.unique(np.concatenate(parts))


def excluded_mask(records, digests, chunk=200000):
    """True for BTDATA1 rows that must not be used for training"""
    out = np.zeros(len(records), bool)
    for i in range(0, len(records), chunk):
        b, stm = record_boards(records[i:i + chunk])
        d = canon_digests(b, stm)
        j = np.minimum(np.searchsorted(digests, d), len(digests) - 1)
        out[i:i + chunk] = digests[j] == d
    return out


def filter_pack(a):
    digests = load(a.manifest, a.tier)
    size = Path(a.input).stat().st_size
    if size == 0 or size % 32:
        raise SystemExit('input is not a whole number of 32-byte BTDATA1 records')
    if Path(a.out).resolve() == Path(a.input).resolve() or Path(a.out).exists():
        raise SystemExit('refusing to overwrite: ' + a.out)
    rec = np.memmap(a.input, np.uint8, 'r').reshape(-1, 32)
    bad = excluded_mask(rec, digests)
    with open(a.out, 'xb') as f:
        for i in range(0, len(rec), 1000000):
            f.write(np.asarray(rec[i:i + 1000000])[~bad[i:i + 1000000]].tobytes())
    rep = dict(version=VERSION, tiers=a.tier, input_rows=len(rec), removed=int(bad.sum()), kept=int((~bad).sum()),
               input_sha256=hashlib.sha256(Path(a.input).read_bytes()).hexdigest(), output_sha256=hashlib.sha256(Path(a.out).read_bytes()).hexdigest(),
               manifest_sha256=hashlib.sha256((Path(a.manifest) / 'manifest.json').read_bytes()).hexdigest(), coverage='PARTIAL (committed holdouts only)')
    print(json.dumps(rep))
    if a.report:
        Path(a.report).write_text(json.dumps(rep, indent=1) + '\n')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='cmd', required=True)
    b = s.add_parser('build'); b.add_argument('--repo', default='.'); b.add_argument('--out', required=True); b.add_argument('--hex')
    f = s.add_parser('filter'); f.add_argument('--manifest', required=True); f.add_argument('--in', dest='input', required=True)
    f.add_argument('--out', required=True); f.add_argument('--tier', default='AB', choices=['A', 'AB']); f.add_argument('--report')
    a = p.parse_args(argv)
    build(a) if a.cmd == 'build' else filter_pack(a)


if __name__ == '__main__':
    main()
