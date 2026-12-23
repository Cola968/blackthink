import hashlib
import json
import sys
from pathlib import Path

import chess
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import holdout_manifest as hm  # noqa: E402
import holdout_recheck as rc  # noqa: E402
import nnue_pack  # noqa: E402

A = 'r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3'
B = '8/5k2/8/3p4/3P4/4K3/8/8 w - - 0 1'
C = '8/8/4k3/8/2R5/4K3/8/8 w - - 0 1'


def record(fen):
    return nnue_pack.pack_board(chess.Board(fen), 0, 255, 0)


def make_pack(path, fens):
    path.mkdir(parents=True)
    data = b''.join(map(record, fens))
    (path / 'train-00000.btd').write_bytes(data)
    (path / 'manifest.json').write_text(json.dumps(dict(format='BTDATA1', files=[dict(file='train-00000.btd', split='train', rows=len(fens), sha256=hashlib.sha256(data).hexdigest())])))
    return hashlib.sha256((path / 'manifest.json').read_bytes()).hexdigest()


def manifest(path):
    path.mkdir()
    files = {}
    for t in 'AB':
        name = f'tier{t}-positions.u64'
        (path / name).write_bytes(b'\x01' * 8)
        files[t] = dict(files={name: hashlib.sha256(b'\x01' * 8).hexdigest()})
    (path / 'manifest.json').write_text(json.dumps(dict(version=hm.VERSION, tiers=files)))


def run(tmp_path, *extra, absent=True):
    args = ['--scan', str(tmp_path / 'data'), '--manifest', str(tmp_path / 'm'), '--out', str(tmp_path / 'r.json'), *extra]
    if absent:
        used = {x.split('=')[0] for x in extra if '=' in x}
        for k in rc.REQUIRED:
            if k not in used:
                args += ['--absent', f'{k}=test']
    code = rc.main(args)
    return code, json.loads((tmp_path / 'r.json').read_text())


@pytest.fixture
def world(tmp_path):
    manifest(tmp_path / 'm')
    msha = make_pack(tmp_path / 'data/pack', [A, B])
    (tmp_path / 'data/run').mkdir()
    (tmp_path / 'data/run/config.json').write_text(json.dumps(dict(pack_manifest_sha256=msha)))
    return tmp_path


def test_clean_pack_passes_only_when_every_set_is_covered(world):
    f = world / 'local.csv'
    f.write_text('fen\n' + C + '\n')
    assert run(world, '--local', f'sealed600={f}')[0] == 0
    code, rep = run(world, '--local', f'sealed600={f}', absent=False)
    assert code == 3 and 'exclude-keys' in rep['not_covered']


@pytest.mark.parametrize('kind', ['csv', 'hex', 'npy', 'pgn', 'openings'])
def test_overlap_names_the_run_in_every_input_format(world, kind):
    mirrored = chess.Board(B).mirror()
    if kind == 'csv':
        f = world / 'x.csv'; f.write_text('fen\n' + mirrored.fen() + '\n')
    elif kind == 'hex':
        f = world / 'x.hex'; f.write_text(nnue_pack.network_key(record(mirrored.fen())).hex() + '\n')
    elif kind == 'npy':
        f = world / 'x.npy'; np.save(f, np.frombuffer(record(mirrored.fen()), np.uint8).reshape(1, 32))
    elif kind == 'pgn':
        f = world / 'x.pgn'; f.write_text(f'[FEN "{mirrored.fen()}"]\n[SetUp "1"]\n\n*\n')
    else:  # an opening line under an arbitrary name that leads to pack position A
        f = world / 'book.txt'; f.write_text('e2e4 e7e5 g1f3 b8c6 f1c4\n')
    code, rep = run(world, '--local', f'sealed600={f}')
    assert code == 2 and rep['status'] == 'OVERLAP'
    assert [Path(r['run']).name for r in rep['affected_runs']] == ['run']


def test_empty_or_wrong_local_file_is_refused(world):
    f = world / 'empty.csv'; f.write_text('nothing here\n')
    with pytest.raises(SystemExit):
        run(world, '--local', f'sealed600={f}')


def test_run_without_its_pack_is_not_cleared(world):
    (world / 'data/run/config.json').write_text(json.dumps(dict(pack_manifest_sha256='0' * 64)))
    assert run(world)[0] == 3
