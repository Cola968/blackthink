#!/usr/bin/env python3
"""Metadata-only count correction audit, never opens historical worker/complete rows."""
import collections, json, pathlib, re
root=pathlib.Path('gen17-night')
reports=0; workers=0; all_workers=0; attempts=0; completed=0; distribution=collections.Counter(); partial={}
for d in sorted(root.glob('shard-*')):
    assert d.is_dir() and not d.is_symlink()
    names={f.name for f in d.glob('worker*.jsonl')}
    all_workers+=len(names)
    rp=d/'REPORT.json'
    if not rp.exists():
        assert (d/'jobs.json').is_file() and not (d/'games-complete.jsonl').exists()
        partial[d.name]=len(names)
        continue
    r=json.loads(rp.read_bytes()); listed={n for n in r['files'] if re.fullmatch(r'worker\d+\.jsonl',n)}
    assert names==listed and len(names)==r['workers']
    for n in listed|{'jobs.json','games-complete.jsonl'}:
        assert (d/n).is_file() and re.fullmatch(r'[0-9a-f]{64}',r['files'][n])
    reports+=1; workers+=len(names); attempts+=r['games_attempted']; completed+=r['valid_complete_games']; distribution[len(names)]+=1
assert (reports,workers,attempts,completed)==(432,3174,528440,184819)
assert distribution=={4:3,6:135,8:294} and all_workers==3198
assert partial=={'shard-244535600-2400-40000':8,'shard-244540400-2400-40000':8,'shard-244705280-2400-40000':8}
print(json.dumps(dict(metadata_only=True,report_backed_shards=reports,report_backed_workers=workers,report_worker_distribution=distribution,claimed_attempts=attempts,claimed_complete=completed,report_backed_refs=reports*3+workers,all_workers=all_workers,reportless_partial_workers=partial,worker_listing_mismatches=0,actual_raw_replay=False,actual_raw_sha_revalidation=False),sort_keys=True))
