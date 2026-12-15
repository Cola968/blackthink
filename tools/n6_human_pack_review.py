#!/usr/bin/env python3
"""Read-only local audit; no training, receipt signing, or approval.
Reconcile every packed row to its selected source game, position and label receipt.
Replay the filtered PGN and the sealed holdout locally; only aggregate output.
"""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from n6_human_pack import (START, RESULTS, PARAMS, ENGINE_SHA, LABEL_NODES,
    QC_NODES, canonical_key, game_hash, load_selection, recheck_exclusions,
    source_review, exclude_games, pack_fen, sha)
from n6_wdl_pilot import TEACHER_SHA, verify_pack


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def reconcile_records(pack, rows, labels, manifest, qc):
    require(len(rows) == len(labels), 'selection/label count mismatch')
    expected = Counter()
    dispositions = Counter()
    accepted = {}
    entries = {e['split']: e for e in manifest['files']}
    require(len(manifest['files']) == len(entries) == 2 and set(entries) == {'train', 'validation'},
            'expected a single shard per split in this bounded pack')
    seen = set()
    with (pack / entries['train']['file']).open('rb') as tr, (pack / entries['validation']['file']).open('rb') as va:
        streams = {'train': tr, 'validation': va}
        for row, item in zip(rows, labels):
            rid = row['id']
            require(item['id'] == rid and item['game_index'] == row['game_index'], f'label identity mismatch row {rid}')
            why, lab = item['disposition'], item['label']
            require(why in {'accepted','no_exact_score','mate','large_score','tactical_bestmove'}, f'unknown disposition row {rid}')
            dispositions[why] += 1
            require((why == 'accepted') == (lab is not None), f'disposition/label mismatch row {rid}')
            if lab is None:
                continue
            cp = lab['score_cp']
            require(type(cp) is int and -1000 <= cp <= 1000 and type(lab['depth']) is int and lab['depth'] > 0
                    and type(lab['nodes']) is int and lab['nodes'] > 0, f'invalid label row {rid}')
            key = canonical_key(row['fen'])
            require(key not in seen, f'duplicate accepted model key row {rid}')
            seen.add(key)
            split = row['split']
            expected_record = pack_fen(row['fen'], cp, row['wdl'], row['game_index'])
            require(streams[split].read(32) == expected_record, f'BTDATA byte mismatch row {rid} split {split}')
            expected[split] += 1
            accepted[rid] = lab
        require(all(not stream.read(1) for stream in streams.values()), 'unexpected trailing BTDATA records')
    require(dict(expected) == manifest['rows'] == qc['rows'], 'accepted count mismatch')
    require(dict(dispositions) == qc['label_filters'], 'filter count mismatch')
    return accepted, dict(expected), dict(dispositions)


def replay_pgn(pgn, rows, games, holdout_path, blocked, accepted, min_elo):
    import chess.pgn
    by_game = defaultdict(list)
    for r in rows:
        by_game[r['game_index']].append(r)
    by_ordinal = {g['source_ordinal']: g for g in games}
    require(len(by_ordinal) == len(games), 'duplicate selected source ordinal')
    with holdout_path.open(encoding='utf-8-sig', newline='') as f:
        holdout = list(csv.DictReader(f))
    require(holdout and all({'fen','ply','game_sha256'} <= set(r) for r in holdout), 'sealed holdout needs fen/ply/game_sha256')
    held = defaultdict(list)
    for r in holdout:
        held[r['game_sha256']].append(r)
    require(set(held).issubset(blocked) and not set(held).intersection(g['game_sha256'] for g in games), 'holdout game membership mismatch')
    selected_seen, held_seen = set(), set()
    with pgn.open(encoding='utf-8-sig', errors='strict') as fp:
        ordinal = -1
        while (game := chess.pgn.read_game(fp)) is not None:
            ordinal += 1
            moves = [m.uci() for m in game.mainline_moves()]
            gid = game_hash(moves)
            selected = by_ordinal.get(ordinal)
            if selected is None and gid not in held:
                continue
            headers = game.headers
            require(not game.errors and game.board().fen() == START and headers.get('Result') in RESULTS,
                    f'invalid source PGN game at ordinal {ordinal}')
            require(not any(headers.get(t,'').upper() == 'BOT' for t in ('WhiteTitle','BlackTitle'))
                    and 'bot' not in headers.get('Event','').lower()
                    and not any(headers.get(t,'').lower() == 'blackthink' for t in ('White','Black'))
                    and min(int(headers[t]) for t in ('WhiteElo','BlackElo')) >= min_elo,
                    f'source header policy mismatch ordinal {ordinal}')
            requests = defaultdict(list)
            if selected is not None:
                require(selected['game_sha256'] == gid and selected['moves'] == moves and selected['result'] == headers['Result'],
                        f'selected source game mismatch ordinal {ordinal}')
                selected_seen.add(ordinal)
                for r in by_game[selected['game_index']]:
                    requests[r['ply']].append((r, True))
            if gid in held:
                require(selected is None, 'selected game reaches holdout')
                held_seen.add(gid)
                for r in held[gid]:
                    requests[int(r['ply'])].append((r, False))
            board = game.board()
            require(all(0 <= p < len(moves) for p in requests), f'ply out of range ordinal {ordinal}')
            for ply, move in enumerate(game.mainline_moves()):
                for r, is_selected in requests.get(ply, []):
                    require(board.fen() == r['fen'] and not board.is_check(), f'FEN replay mismatch ordinal {ordinal} ply {ply}')
                    if is_selected:
                        white = RESULTS[headers['Result']]
                        require(r['wdl'] == (white if board.turn else 2-white), f'WDL mismatch row {r["id"]}')
                        if r['id'] in accepted:
                            best = board.parse_uci(accepted[r['id']]['best'])
                            require(best in board.legal_moves and not board.is_capture(best) and not best.promotion,
                                    f'accepted label not legal quiet best move row {r["id"]}')
                board.push(move)
    require(selected_seen == set(by_ordinal) and held_seen == set(held), 'source games not completely replayed')
    return {'selected_games_replayed':len(selected_seen), 'selected_positions_replayed':len(rows),
            'sealed_holdout_games_replayed':len(held_seen), 'sealed_holdout_positions_replayed':len(holdout),
            'sealed_holdout_source_game_overlap':0}


def audit(args):
    selection, pack = args.selection.resolve(), args.pack.resolve()
    m, rows, games = load_selection(selection)
    require(sha(args.source_pgn) == m['pgn_sha256'] and sha(args.source_review) == m['source_review_sha256']
            and source_review(args.source_pgn,args.source_review) == m['source_review'], 'source provenance mismatch')
    require(len(args.exclude_csv) == 3 and args.exclude_csv[-1].resolve() == args.sealed_holdout.resolve(),
            'provide dev, historical, sealed CSVs in original order')
    recheck_exclusions(m,rows,games,args.exclude_csv,args.exclude_game_hashes)
    pack_hash, counts, _ = verify_pack(pack)
    manifest, qc = read_json(pack/'manifest.json'), read_json(pack/'qc.json')
    require(manifest['source_kind'] == 'independent_human_games' and manifest['release_approved'] is False,
            'expected quarantined human pilot')
    require(manifest['source_selection_sha256'] == sha(selection/'manifest.json') and
            manifest['label_receipt_sha256'] == sha(pack/'labels.jsonl'), 'pack input hash mismatch')
    teacher = {'engine_sha256':ENGINE_SHA, 'net_sha256':TEACHER_SHA, 'hash_mb':16, 'threads':1,
               'search_params':PARAMS, 'nodes':LABEL_NODES,'qc_nodes':QC_NODES,
               'source_manifest_sha256':sha(selection/'manifest.json')}
    require(manifest['teacher'] == qc['config'] == teacher and qc['pack_manifest_sha256'] == pack_hash,
            'teacher/QC manifest mismatch')
    require(qc['selection_exclusion_sha256'] == m['exclusion_sha256'] and
            qc['excluded_game_hashes_sha256'] == m['excluded_game_hashes_sha256'], 'QC exclusion provenance mismatch')
    labels = [json.loads(line) for line in (pack/'labels.jsonl').read_text(encoding='utf-8').splitlines()]
    accepted, verified_counts, filters = reconcile_records(pack,rows,labels,manifest,qc)
    require(verified_counts == counts, 'verified counts mismatch')
    source = replay_pgn(args.source_pgn, rows, games, args.sealed_holdout,
                        exclude_games(args.exclude_game_hashes), accepted, m['min_elo'])
    require(sha(args.source_pgn) == m['pgn_sha256'] and sha(pack/'labels.jsonl') == manifest['label_receipt_sha256']
            and verify_pack(pack)[0] == pack_hash, 'audit inputs changed during review')
    return {'status':'PASS_LOCAL_BYTE_AND_GAME_REPLAY_CHECKS', 'pack_manifest_sha256':pack_hash,
            'qc_sha256':sha(pack/'qc.json'), 'selection_manifest_sha256':sha(selection/'manifest.json'),
            'checked_btd_rows':verified_counts,'labels_checked':len(labels),'filters':filters,
            'exclusion_sha256':m['exclusion_sha256'], 'excluded_game_hashes_sha256':m['excluded_game_hashes_sha256'],
            'exact_or_mirrored_suite_overlap':0,'cross_split_model_key_overlap':0, 'source_replay':source,
            'limitations':['Filtered PGN identity/replay only, not re-derivation from original compressed Lichess archive.',
                           'Headers cannot prove absence of engine assistance; dev-504 origin game metadata missing; historical 515 game-hash convention unverified.',
                           'Packed scores match saved labels; no independent chess adjudication.',
                           'Held-out source keys counted, no FEN/game contents exposed. Human review still required.'],
            'training_approved':False,'release_approved':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for field in ('selection','pack','source-pgn','source-review','exclude-game-hashes','sealed-holdout'):
        p.add_argument('--'+field,required=True,type=Path)
    p.add_argument('--exclude-csv',required=True,type=Path,nargs=3)
    a=p.parse_args()
    print(json.dumps(audit(a),indent=2))

if __name__ == '__main__':
    main()
