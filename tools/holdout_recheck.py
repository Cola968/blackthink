#!/usr/bin/env python3
"""Full holdout re-check on the owner's PC: every data pack against the local-only exclusion sets, then name the affected runs.

  py -I tools/holdout_recheck.py --scan <dirs with packs and runs> --out recheck.json
        --local sealed600=<file> --local exclude-keys=<exclude-keys.hex> --local label-set=<set.npy> ...
        --absent unknown-local="checked by the owner, nothing else" ...

Every id in REQUIRED must be given as --local (file or directory) or declared --absent with a reason, otherwise the result is
INCOMPLETE and no pack is cleared. Accepted inputs: .hex (25-byte network keys), .npy / .btd (32-byte records), PGN, and text
files containing FENs or opening lines. The committed tiers A and B are checked again as well.
Exit code: 0 PASS, 2 OVERLAP (clean the packs, retrain and re-evaluate the listed runs), 3 INCOMPLETE.
The report holds counts and file hashes only, no positions. A PASS is a data check; it promotes nothing."""
import argparse, hashlib, json, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import holdout_manifest as hm  # noqa: E402

REQUIRED = {
    'sealed600': 'sealed_human_holdout_600.csv',
    'exclude-keys': 'gen2-run/exclude-keys.hex (103,790 keys)',
    'positions512': 'positions512.csv',
    'label-set': 'n7/label-quality/set.npy',
    'testset-1223': 'independent test set of 2026-12-23',
    'openings': 'opening files gen2-run/n7/openings-*.txt (and others no committed match used)',
    'release-games': 'Gen16 / R0 / R3 release and SPRT game files',
    'unknown-local': 'any other uncommitted or local-branch evaluation data',
}
TEXT = ('.pgn', '.jsonl', '.json', '.csv', '.txt', '.tsv', '.md', '.epd', '.fen', '.gz')


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def records_digests(rec, chunk=200000):
    return [hm.canon_digests(*hm.record_boards(rec[i:i + chunk])) for i in range(0, len(rec), chunk)]


def digests_from(path):
    """all positions of a local set (file or directory) -> (sorted digests, [(file name, sha256, positions)])"""
    path = Path(path)
    files = sorted(q for q in path.rglob('*') if q.is_file()) if path.is_dir() else [path]
    parts, used = [], []
    for f in files:
        ext = f.suffix.lower()
        before = sum(map(len, parts))
        if ext == '.hex':
            keys = [bytes.fromhex(x) for x in f.read_text().split()]
            if any(len(k) != 25 for k in keys):
                raise SystemExit(f'{f}: keys must be 25 bytes')
            rec = np.zeros((len(keys), 32), np.uint8)
            if keys:
                k = np.frombuffer(b''.join(keys), np.uint8).reshape(-1, 25)
                rec[:, :24] = k[:, :24]; rec[:, 27] = k[:, 24]
            parts += records_digests(rec)
        elif ext in ('.npy', '.btd'):
            a = np.load(f, allow_pickle=False) if ext == '.npy' else np.fromfile(f, np.uint8).reshape(-1, 32)
            if a.dtype != np.uint8 or a.ndim != 2 or a.shape[1] != 32:
                raise SystemExit(f'{f}: expected uint8 records of shape (n, 32)')
            parts += records_digests(a)
        elif ext in TEXT:
            acc = hm.Acc()
            stats = dict.fromkeys(('pgn', 'jsonl_pgn', 'fen', 'lines'), 0)
            # a .txt/.tsv given as an exclusion set may be an opening file under any name: read lines of moves as openings
            name = 'openings-local.txt' if ext == '.txt' and f.name.lower() != 'n5-critical.txt' else f.name
            data = f.read_bytes()
            try:
                hm.add_text(acc, name, data, set(), stats)
            except ValueError:
                if name == f.name:
                    raise
                acc = hm.Acc()
                hm.add_text(acc, f.name, data, set(), stats)
            boards = [hm.fen_board(*s.split()) for s in sorted(acc.pos)]
            if boards:
                parts.append(hm.canon_digests(np.stack([b for b, _ in boards]), np.array([s for _, s in boards], np.uint8)))
        else:
            if path.is_dir():
                continue
            raise SystemExit(f'{f}: unsupported file type')
        used.append(dict(file=f.name, sha256=sha(f), positions=sum(map(len, parts)) - before))
    if not any(u['positions'] for u in used):
        raise SystemExit(f'{path}: no positions found (wrong file or unsupported format)')
    return np.unique(np.concatenate(parts)), used


def find_packs_and_runs(roots):
    packs, runs = {}, []
    for root in roots:
        for p in sorted(Path(root).rglob('*.json')):
            if p.name not in ('manifest.json', 'config.json'):
                continue
            try:
                m = json.loads(p.read_text())
            except (ValueError, UnicodeDecodeError):
                continue
            if not isinstance(m, dict):
                continue
            if p.name == 'manifest.json' and m.get('format') == 'BTDATA1':
                packs[p.parent.resolve()] = m
            elif p.name == 'config.json' and 'pack_manifest_sha256' in m:
                runs.append((p.parent.resolve(), m))
    return packs, runs


def hits(rec, digests, chunk=200000):
    return hm.excluded_mask(rec, digests, chunk) if len(digests) else np.zeros(len(rec), bool)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--scan', action='append', required=True, type=Path)
    p.add_argument('--local', action='append', default=[], help='ID=PATH (repeatable, ids may repeat)')
    p.add_argument('--absent', action='append', default=[], help='ID=reason')
    p.add_argument('--manifest', type=Path, default=HERE.parent / 'docs/holdout/20261223')
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args(argv)
    sets, sources, provided, absent = {}, {}, {}, {}
    for item in a.local:
        key, path = item.split('=', 1)
        if key not in REQUIRED:
            p.error(f'unknown id {key}; known: {", ".join(REQUIRED)}')
        provided.setdefault(key, []).append(path)
    for item in a.absent:
        key, reason = item.split('=', 1)
        if key not in REQUIRED or not reason.strip() or key in provided:
            p.error(f'--absent needs a known id, a reason and no --local for the same id: {item}')
        absent[key] = reason
    for key, paths in provided.items():
        got = [digests_from(x) for x in paths]
        sets[key] = np.unique(np.concatenate([d for d, _ in got]))
        sources[key] = [u for _, used in got for u in used]
    sets['committed-AB'] = hm.load(a.manifest, 'AB')
    missing = sorted(set(REQUIRED) - set(provided) - set(absent))

    packs, runs = find_packs_and_runs(a.scan)
    if not packs:
        raise SystemExit('no BTDATA1 packs found under --scan')
    results, affected, broken = [], {}, []
    for path, m in packs.items():
        msha = sha(path / 'manifest.json')
        entry = dict(pack=str(path), manifest_sha256=msha, shards=[])
        for f in m.get('files', []):
            fp = path / f['file']
            if not fp.is_file() or sha(fp) != f['sha256']:
                broken.append(f'{fp}: missing or checksum mismatch')
                continue
            rec = np.memmap(fp, np.uint8, 'r').reshape(-1, 32) if fp.stat().st_size else np.zeros((0, 32), np.uint8)
            counts = {k: int(hits(rec, d).sum()) for k, d in sets.items()}
            entry['shards'].append(dict(file=f['file'], split=f.get('split'), rows=len(rec), overlaps={k: v for k, v in counts.items() if v}))
        if any(s['overlaps'] for s in entry['shards']):
            affected[msha] = str(path)
        results.append(entry)
    bad_runs = [dict(run=str(r), pack_manifest_sha256=c['pack_manifest_sha256']) for r, c in runs if c['pack_manifest_sha256'] in affected]
    known = {x['manifest_sha256'] for x in results}
    orphans = [str(r) for r, c in runs if c['pack_manifest_sha256'] not in known]
    if affected:
        status = 'OVERLAP'
    elif missing or broken or orphans:
        status = 'INCOMPLETE'
    else:
        status = 'PASS'
    report = dict(status=status, tool_sha256=sha(__file__), committed_manifest_sha256=sha(a.manifest / 'manifest.json'),
                  local_sets=sources, declared_absent=absent, not_covered={k: REQUIRED[k] for k in missing}, packs=results,
                  affected_runs=bad_runs, runs_whose_pack_was_not_found=orphans, unreadable_shards=broken)
    a.out.write_text(json.dumps(report, indent=1) + '\n')
    print(f'{status}: {len(results)} packs, {len(affected)} with overlaps, {len(bad_runs)} affected runs, '
          f'{len(missing)} required sets not covered, {len(orphans)} runs without pack, {len(broken)} unreadable shards -> {a.out}')
    return {'PASS': 0, 'OVERLAP': 2, 'INCOMPLETE': 3}[status]


if __name__ == '__main__':
    sys.exit(main())
