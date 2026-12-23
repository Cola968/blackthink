#!/usr/bin/env python3
"""Data audit that runs before any training. Read-only on BTDATA1 packs.

  python data_audit.py --pack DIR [--holdout docs/holdout/20261223] [--out report.json] [--waive NAME ...]
Exit 0 = may be trained on (warnings possible), 2 = a FAIL criterion is hit. --waive NAME turns that FAIL into a warning and records it
(for deliberate experiments, e.g. the single-colour arm).

Why each FAIL exists: side_to_move (N1: an even sampling step recorded one colour only), perspective (scores stored from White's view would
train the net with inverted targets for Black), validity, holdout, split_overlap, duplicates, scores (constant or saturated labels).
Positions are compared as the net sees them (placement + side to move), also colour- and file-mirrored (holdout_manifest.canon_digests)."""
import argparse, hashlib, json, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import holdout_manifest as hm  # noqa: E402

VALUE = np.array([1, 3, 3, 5, 9, 0, -1, -3, -3, -5, -9, 0, 0], np.int64)  # white view, by piece code 0..11, 12 = empty
NPM = np.array([0, 1, 1, 2, 4, 0, 0, 1, 1, 2, 4, 0, 0], np.int64)        # game phase, 24 = all pieces


def read(pack):
    man = json.loads((pack / 'manifest.json').read_text())
    if man.get('format') != 'BTDATA1':
        raise ValueError('not a BTDATA1 pack')
    splits, bad = {}, []
    for f in man['files']:
        data = (pack / f['file']).read_bytes()
        if len(data) % 32 or hashlib.sha256(data).hexdigest() != f['sha256']:
            bad.append(f['file'])
            continue
        splits.setdefault(f['split'], []).append(np.frombuffer(data, np.uint8).reshape(-1, 32))
    return {k: np.concatenate(v) for k, v in splits.items()}, bad


def keys(a):
    k = np.ascontiguousarray(np.concatenate([a[:, :24], a[:, 27:28]], axis=1))
    return np.frombuffer(k.tobytes(), 'V25')


def take(n, limit, seed=1):
    return np.arange(n) if n <= limit else np.sort(np.random.default_rng(seed).choice(n, limit, replace=False))


def canon(a, chunk=200000):
    return np.concatenate([hm.canon_digests(*hm.record_boards(a[i:i + chunk])) for i in range(0, len(a), chunk)]) if len(a) else np.empty(0, np.uint64)


def corr(x, y):
    return float(np.corrcoef(x, y)[0, 1]) if len(x) > 2 and x.std() > 0 and y.std() > 0 else 0.0


def share(mask):
    return round(float(np.mean(mask)), 4) if len(mask) else None


def split_report(a, limit):
    b, stm = hm.record_boards(a)
    score = a[:, 24:26].copy().view('<i2').reshape(-1).astype(np.int64)
    result = a[:, 26].astype(np.int64)
    material = VALUE[b].sum(1) * np.where(stm == 1, -1, 1)
    phase = np.minimum(NPM[b].sum(1), 24)
    pieces = (b != hm.EMPTY).sum(1)
    r = dict(rows=len(a), black_to_move=round(float(stm.mean()), 4),
             phase={'opening (20-24)': share(phase >= 20), 'middlegame (9-19)': share((phase >= 9) & (phase < 20)), 'endgame (0-8)': share(phase <= 8)},
             pieces={'<=7': share(pieces <= 7), '8-15': share((pieces > 7) & (pieces <= 15)), '16-23': share((pieces > 15) & (pieces <= 23)), '24-32': share(pieces > 23)},
             material={'equal': share(material == 0), '|1-2|': share((np.abs(material) >= 1) & (np.abs(material) <= 2)), '|>=3|': share(np.abs(material) >= 3)},
             score=dict(mean=round(float(score.mean()), 1), std=round(float(score.std()), 1), le50=share(np.abs(score) <= 50),
                        le200=share((np.abs(score) > 50) & (np.abs(score) <= 200)), le600=share((np.abs(score) > 200) & (np.abs(score) <= 600)),
                        gt600=share(np.abs(score) > 600), extreme_ge1000=share(np.abs(score) >= 1000)),
             results={'loss': share(result == 0), 'draw': share(result == 1), 'win': share(result == 2), 'none': share(result == 255)})
    persp = {}
    for side, name in ((0, 'white'), (1, 'black')):
        m = stm == side
        decisive = m & ((result == 0) | (result == 2)) & (np.abs(score) >= 100)
        persp[name] = dict(rows=int(m.sum()), mean_score=round(float(score[m].mean()), 1) if m.any() else None,
                           corr_material_score=round(corr(material[m].astype(float), score[m].astype(float)), 3),
                           sign_agrees_with_result=share((score[decisive] > 0) == (result[decisive] == 2)), decisive=int(decisive.sum()))
    r['perspective'] = persp
    game = a[:, 28:32].copy().view('<u4').reshape(-1)
    ids, inv, count = np.unique(game, return_inverse=True, return_counts=True)
    black = np.bincount(inv.reshape(-1), weights=stm, minlength=len(ids))
    many = count >= 4
    r['games'] = dict(ids=len(ids), single_colour_share_of_games_with_4_rows=share((black[many] == 0) | (black[many] == count[many])))
    r['exact_duplicate_share'] = round(1 - len(np.unique(keys(a))) / len(a), 5)
    i = take(len(a), limit)
    d = canon(a[i])
    r['mirrored_duplicate_share'] = round(1 - len(np.unique(d)) / len(d), 5)
    r['symmetry_rows_checked'] = len(i)
    return r


def position_checks(a, limit=20000):
    """legality, check and mate on a sample (python-chess)"""
    import chess
    b, stm = hm.record_boards(a[take(len(a), limit, 2)])
    invalid = check = mate = 0
    for row, s in zip(b, stm):
        board = chess.Board(None)
        for sq in np.nonzero(row != hm.EMPTY)[0]:
            board.set_piece_at(int(sq), chess.Piece(int(row[sq]) % 6 + 1, int(row[sq]) < 6))
        board.turn = not bool(s)
        problems = board.status() & ~(chess.STATUS_BAD_CASTLING_RIGHTS | chess.STATUS_INVALID_EP_SQUARE)
        if problems:
            invalid += 1
            continue
        if board.is_check():
            check += 1
            mate += not any(board.generate_legal_moves())
    return dict(checked=len(b), invalid=invalid, in_check=check, checkmate=mate)


def features(a, limit=200000):
    """king buckets and active BT-A3 features, computed by the trainer's own decoder"""
    import torch
    import nnue_train as nt
    part = torch.from_numpy(np.array(a[take(len(a), limit, 3)]))
    seen = np.zeros(nt.NUM_FEATURES_KB, bool)
    buckets = np.zeros(nt.KING_BUCKETS, np.int64)
    for i in range(0, len(part), 16384):
        d = nt.decode(part[i:i + 16384], 3, 1, need_classical=False)
        for name in ('f_stm', 'f_nstm'):
            f = d[name].numpy()
            valid = f < nt.NUM_FEATURES_KB
            seen[f[valid]] = True
            buckets += np.bincount(np.where(valid, f, nt.NUM_FEATURES_KB).min(1) // 768, minlength=nt.KING_BUCKETS)[:nt.KING_BUCKETS]
    # pawns on rank 1/8 and the own king outside files a-d cannot occur
    return dict(rows=len(part), king_bucket_share=[round(float(x), 4) for x in buckets / buckets.sum()], active_feature_share=round(float(seen.mean()), 4))


def audit(pack, holdout=None, limit=1_000_000, waive=()):
    splits, bad_files = read(Path(pack))
    if 'train' not in splits:
        raise ValueError('pack has no train split')
    rep = dict(pack=Path(pack).name, manifest_sha256=hashlib.sha256((Path(pack) / 'manifest.json').read_bytes()).hexdigest(), splits={})
    fails, warns = {}, []
    if bad_files:
        fails['validity'] = f'shards with wrong size or checksum: {bad_files}'
    for name, a in splits.items():
        if not len(a):
            continue
        r = rep['splits'][name] = split_report(a, limit)
        r['positions'] = position_checks(a)
        n = len(a)
        if not 0.40 <= r['black_to_move'] <= 0.60:
            fails.setdefault('side_to_move', f'{name}: black to move {r["black_to_move"]:.3f} (allowed 0.40..0.60)')
        elif not 0.47 <= r['black_to_move'] <= 0.53:
            warns.append(f'{name}: black to move {r["black_to_move"]:.3f}')
        for side, p in r['perspective'].items():
            if p['rows'] >= 500 and p['corr_material_score'] < 0.2:
                fails.setdefault('perspective', f'{name}: {side} to move, corr(material, score) = {p["corr_material_score"]} (< 0.2)')
            if p['decisive'] >= 500 and p['sign_agrees_with_result'] < 0.6:
                fails.setdefault('perspective', f'{name}: {side} to move, score sign agrees with the result in only {p["sign_agrees_with_result"]}')
        if r['positions']['invalid']:
            fails.setdefault('validity', f'{name}: {r["positions"]["invalid"]} illegal positions in the sample')
        if r['positions']['checkmate']:
            warns.append(f'{name}: {r["positions"]["checkmate"]} checkmate positions in the sample')
        if r['exact_duplicate_share'] > 0.2:
            fails.setdefault('duplicates', f'{name}: exact duplicates {r["exact_duplicate_share"]:.3f}')
        elif r['exact_duplicate_share'] > 0.02 or r['mirrored_duplicate_share'] > 0.05:
            warns.append(f'{name}: duplicates exact {r["exact_duplicate_share"]:.3f}, mirrored {r["mirrored_duplicate_share"]:.3f}')
        if n >= 1000 and (r['score']['std'] < 20 or r['score']['extreme_ge1000'] > 0.2):
            fails.setdefault('scores', f'{name}: score std {r["score"]["std"]}, share |cp| >= 1000 {r["score"]["extreme_ge1000"]}')
        elif r['score']['extreme_ge1000'] > 0.05:
            warns.append(f'{name}: share |cp| >= 1000 {r["score"]["extreme_ge1000"]}')
        if r['results']['none'] > 0.5:
            warns.append(f'{name}: {r["results"]["none"]:.2f} rows without game result (only usable with lambda 0)')
        elif max(r['results'][k] for k in ('loss', 'draw', 'win')) > 0.9:
            warns.append(f'{name}: one game result covers more than 90 %')
        for k, v in r['phase'].items():
            if v < 0.03 and n >= 10000:
                warns.append(f'{name}: {k} only {v:.3f}')
        if (r['games']['single_colour_share_of_games_with_4_rows'] or 0) > 0.5:
            warns.append(f'{name}: most games contribute one side to move only')
    train = splits['train']
    rep['features'] = features(train)
    if len(train) >= 100000:
        thin = [i for i, v in enumerate(rep['features']['king_bucket_share']) if v < 0.005]
        if thin:
            warns.append(f'king buckets with < 0.5 % of perspectives: {thin}')
    val = splits.get('validation')
    if val is not None and len(val):
        dv = canon(val[take(len(val), limit)])
        both = np.isin(dv, canon(train))
        rep['train_validation_overlap'] = share(both)
        if both.mean() > 0.01:
            fails['split_overlap'] = f'{both.mean():.3f} of validation positions (or mirrors) are in train'
        elif both.any():
            warns.append(f'{int(both.sum())} validation positions also in train')
    else:
        warns.append('no validation split')
    if holdout:
        held = hm.load(holdout, 'AB')
        hits = {name: int(hm.excluded_mask(a, held).sum()) for name, a in splits.items() if len(a)}
        rep['holdout_hits'] = hits
        if hits.get('train'):
            fails['holdout'] = f'{hits["train"]} train rows are in the exclusion manifest'
    else:
        warns.append('holdout overlap NOT checked (--holdout missing)')
    for name in waive:
        if name in fails:
            warns.append(f'WAIVED {name}: {fails.pop(name)}')
    rep.update(fail=fails, warnings=warns, waived=sorted(waive), verdict='FAIL' if fails else 'PASS')
    return rep


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--pack', type=Path, required=True); p.add_argument('--holdout', type=Path); p.add_argument('--out', type=Path)
    p.add_argument('--max-symmetry-rows', type=int, default=1_000_000); p.add_argument('--waive', nargs='*', default=[])
    a = p.parse_args(argv)
    rep = audit(a.pack, a.holdout, a.max_symmetry_rows, a.waive)
    if a.out:
        a.out.write_text(json.dumps(rep, indent=1) + '\n')
    tr = rep['splits']['train']
    print(f'{rep["verdict"]} {rep["pack"]}: train {tr["rows"]} rows, black to move {tr["black_to_move"]}, exact dup {tr["exact_duplicate_share"]}')
    for k, v in rep['fail'].items():
        print(f'  FAIL {k}: {v}')
    for w in rep['warnings']:
        print(f'  warn {w}')
    return 2 if rep['fail'] else 0


if __name__ == '__main__':
    sys.exit(main())
