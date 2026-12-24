#!/usr/bin/env python3
"""Intake of a quarantined GEN17 package (zip) from the second agent: verify, apply holdout exclusion, write BTDATA1.

  python3 -I tools/gen17/ram_intake.py --zip NE.zip --zip-sha256 HEX --holdout docs/holdout/20261223 \
      --paths docs/holdout/20261224-paths --out DIR [--claim-draws unknown|keep]

Reads the zip in memory (nothing from it is executed or extracted). Every game is replayed; each row's FEN, side to move, best-move
legality and game result are checked, the result is derived from the final board, not taken from the package. Rows hitting holdout
tiers A/B or any path set are dropped. game_index = 100000000 + game seed (our own pool stays below 1000000).
Games ended as 'threefold-next' / '50claim' are claim adjudications: the draw is not on the board and the side to move may be clearly
winning, so by default their WDL is stored as unknown (255); the search score is kept. RESEARCH_ONLY: this does not authorise training."""
import argparse, hashlib, io, json, sys, zipfile
from pathlib import Path

import chess
import numpy as np

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import holdout_manifest as hm  # noqa: E402
from nnue_pack import pack_board  # noqa: E402

GAME_OFFSET = 100_000_000
CLAIMS = ('threefold-next', '50claim')


def need(ok, msg):
    if not ok:
        raise SystemExit('ram_intake: ' + msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def excluded_digests(holdout, paths):
    sets = [hm.load(holdout, ['A', 'B'])]
    man = json.loads((Path(paths) / 'manifest.json').read_text())
    need(man['version'] == hm.VERSION, 'path-set digest version')
    for name, info in man['sets'].items():
        data = (Path(paths) / name).read_bytes()
        need(sha(data) == info['sha256'], 'path-set hash ' + name)
        sets.append(np.frombuffer(data, '<u8'))
    return np.unique(np.concatenate(sets))


def final_result(board):
    """white-POV result of the final board under claim-draw rules, None if the game is not over"""
    out = board.outcome(claim_draw=True)
    return None if out is None else out.result()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--zip', required=True, type=Path)
    p.add_argument('--zip-sha256', required=True)
    p.add_argument('--holdout', required=True, type=Path)
    p.add_argument('--paths', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--claim-draws', choices=('unknown', 'keep'), default='unknown')
    a = p.parse_args()

    blob = a.zip.read_bytes()
    need(sha(blob) == a.zip_sha256, 'archive hash mismatch')
    z = zipfile.ZipFile(io.BytesIO(blob))
    manifest = json.loads(z.read('MANIFEST.json'))
    need(sorted(z.namelist()) == sorted([*manifest, 'MANIFEST.json']), 'archive members differ from MANIFEST.json')
    for name, digest in manifest.items():
        need(sha(z.read(name)) == digest, 'member hash ' + name)
    rows = [json.loads(x) for x in z.read('retained.jsonl').splitlines()]
    games = {}
    for line in z.read('games-complete.jsonl').splitlines():
        g = json.loads(line)
        need(g['seed'] not in games, 'duplicate game')
        games[g['seed']] = g
    by_game = {}
    for r in rows:
        seed = int(r['game_id'].rsplit('-', 1)[1])
        need(r['split'] in ('train_candidate', 'devval'), 'unknown split')
        plies = by_game.setdefault(seed, {})
        need(r['ply'] not in plies, 'duplicate ply')
        plies[r['ply']] = r
    need(set(by_game) <= set(games), 'row without a game')

    records, boards, splits, claim = [], [], [], []
    for seed, plies in sorted(by_game.items()):
        need(0 <= seed < 2 ** 32 - GAME_OFFSET, 'game seed out of range')
        need(len({r['split'] for r in plies.values()}) == 1, 'game in both splits')
        game, board, found = games[seed], chess.Board(), []
        for ply, move in enumerate(game['moves']):
            if ply in plies:
                r = plies[ply]
                need(board.is_valid() and r['fen'] == board.fen(en_passant='legal'), 'FEN differs from replay')
                need(chess.Move.from_uci(r['bestmove']) in board.legal_moves, 'illegal bestmove')
                need(r['actual_nodes'] == 20000 and abs(r['teacher_cp_stm']) <= 1000, 'label outside the declared filter')
                found.append((board.copy(stack=False), r))
            board.push_uci(move)  # raises on an illegal move
        need(len(found) == len(plies), 'row beyond the end of its game')
        result = final_result(board)
        need(result is not None and result == game['result'], 'game result differs from the final board')
        is_claim = game['termination'] in CLAIMS
        for b, r in found:
            stm_score = 1 if result == '1/2-1/2' else 2 if (result == '1-0') == b.turn else 0
            need(r['outcome_stm'] == stm_score / 2, 'outcome orientation')
            wdl = 255 if is_claim and a.claim_draws == 'unknown' else stm_score
            records.append(pack_board(b, r['teacher_cp_stm'], wdl, GAME_OFFSET + seed))
            boards.append(hm.fen_board(b.board_fen(), 'w' if b.turn else 'b'))
            splits.append('train' if r['split'] == 'train_candidate' else 'devval')
            claim.append(is_claim)

    stm = np.array([x[1] for x in boards], np.uint8)
    digests = hm.canon_digests(np.stack([x[0] for x in boards]), stm)
    held = excluded_digests(a.holdout, a.paths)
    start = hm.fen_board(chess.STARTING_BOARD_FEN, 'w')
    need(hm.canon_digests(start[0][None], np.array([0], np.uint8))[0] in held, 'positive control: start position not excluded')
    hit = np.isin(digests, held)
    need(len(np.unique(digests)) == len(digests), 'duplicate canonical positions')

    a.out.mkdir(parents=True, exist_ok=False)
    report = dict(status='RESEARCH_ONLY', archive_sha256=a.zip_sha256, claim_draws=a.claim_draws, game_offset=GAME_OFFSET,
                  input_rows=len(records), excluded=int(hit.sum()), files={})
    for split in ('train', 'devval'):
        keep = [i for i in range(len(records)) if splits[i] == split and not hit[i]]
        data = b''.join(records[i] for i in keep)
        with open(a.out / f'{split}.btd', 'xb') as f:
            f.write(data)
        report['files'][f'{split}.btd'] = dict(rows=len(keep), games=len({records[i][28:32] for i in keep}),
                                               claim_game_rows=sum(claim[i] for i in keep), sha256=sha(data))
    (a.out / 'report.json').write_text(json.dumps(report, indent=1) + '\n')
    print(json.dumps(report, indent=1))


if __name__ == '__main__':
    main()
