import sys,json,csv,struct
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from n6_human_pack import *
D=Path(sys.argv[2]);m,rows,games=load_selection(D/'selection')
paths=[Path(p) for p in sys.argv[3:6]];blocked=exclude_keys(paths);bg=exclude_games(D/'blocked_game_hashes.txt')
recheck_exclusions(m,rows,games,paths,D/'blocked_game_hashes.txt')
tr={g['game_sha256'] for g in games if g['split']=='train'};va={g['game_sha256'] for g in games if g['split']=='validation'}
print('games train/val',len(tr),len(va),'overlap',len(tr&va),'blocked games hit',len((tr|va)&bg))
kt={canonical_key(r['fen']) for r in rows if r['split']=='train'};kv={canonical_key(r['fen']) for r in rows if r['split']=='validation'}
print('cross-split key overlap',len(kt&kv),'suite-key hits',len((kt|kv)&blocked))
lab=[json.loads(l) for l in (D/'humanpack/labels.jsonl').read_text().splitlines()]
print('labels',len(lab),list(lab[0].keys()))
