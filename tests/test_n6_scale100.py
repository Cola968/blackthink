"""Check committed smoke data, including exact dedup and exclusions."""
import json,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n6_scale100 import check_block,scan,totals
root,pack,exclude=map(Path,sys.argv[1:4])
cfg=json.loads((root/'campaign.json').read_text())
raw=scan(root,cfg);m=json.loads((pack/'manifest.json').read_text())
keys={'train':set(),'validation':set()}
for e in m['files']:
    buf=(pack/e['file']).read_bytes()
    assert len(buf)==e['rows']*32
    ks=[buf[i:i+24]+buf[i+27:i+28] for i in range(0,len(buf),32)]
    assert len(ks)==len(set(ks)) and not keys[e['split']].intersection(ks)
    keys[e['split']].update(ks)
assert not keys['train']&keys['validation']
excluded={bytes.fromhex(l) for l in exclude.read_text().splitlines() if l.strip()}
assert not excluded&(keys['train']|keys['validation'])
assert sum(totals(raw).values())==sum(map(len,keys.values()))+m['duplicates']+m['excluded']
with tempfile.TemporaryDirectory() as tmp:
    i=min(raw);b=Path(tmp)/'block';shutil.copytree(root/f'chunk-{i:09}',b)
    p=b/'worker.log';p.write_text(p.read_text()+'\n')
    try:check_block(b,i,cfg);raise AssertionError('corruption accepted')
    except ValueError:pass
print('exact duplicate, split, exclusion, accounting and corruption rejection passed')
