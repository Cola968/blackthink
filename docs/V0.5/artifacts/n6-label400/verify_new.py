import sys,json,csv
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from n6_human_pack import *
O=Path(sys.argv[2]);paths=[Path(p) for p in sys.argv[3:]]
m,rows,games=load_selection(O/'selection');recheck_exclusions(m,rows,games,paths,O/'blocked_game_hashes.txt')
tr={g['game_sha256'] for g in games if g['split']=='train'};va={g['game_sha256'] for g in games if g['split']=='validation'}
kt={canonical_key(r['fen']) for r in rows if r['split']=='train'};kv={canonical_key(r['fen']) for r in rows if r['split']=='validation'}
bl=exclude_keys(paths)
print('games train/val',len(tr),len(va),'overlap',len(tr&va),'| cross-split keys',len(kt&kv),'| suite-key hits',len((kt|kv)&bl))
# pack bytes: identical except score field (bytes 24-25)
for sp in ('train','validation'):
    a=(O/'packs/pack40k'/f'{sp}-00000.btd').read_bytes();b=(O/'packs/pack400k'/f'{sp}-00000.btd').read_bytes()
    assert len(a)==len(b)
    diff=sum(1 for i in range(0,len(a),32) if a[i:i+24]!=b[i:i+24] or a[i+26:i+32]!=b[i+26:i+32])
    sc=sum(1 for i in range(0,len(a),32) if a[i+24:i+26]!=b[i+24:i+26])
    print(sp,'rows',len(a)//32,'rows differing outside score field',diff,'rows with different score',sc)
# every packed record matches selection + label
lab={}
for f in sys.argv[0:0]:pass
