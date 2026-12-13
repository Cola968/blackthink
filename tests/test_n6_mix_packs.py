"""Integration test using disjoint games from the native smoke corpus."""
import sys, tempfile, json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n6_mix_packs import build,ROW,BIT,sha,save
root, campaign, excludes=map(Path,sys.argv[1:4])
cfg=json.loads(campaign.read_text()); m=json.loads((root/'manifest.json').read_text())
with tempfile.TemporaryDirectory() as t:
    t=Path(t)
    for s in ('broad','targeted'):
        dest=t/s;dest.mkdir();files=[];counts={}
        for sp in ('train','validation'):
            arrays=[np.fromfile(root/e['file'],dtype=ROW) for e in m['files'] if e['split']==sp]
            a=np.concatenate(arrays)
            games=np.unique(a['game']); cut=max(1,len(games)//2)
            sel=games[:cut] if s=='broad' else games[cut:]
            a=a[np.isin(a['game'],sel)]
            p=dest/f'{sp}-000.btd';a.tofile(p);counts[sp]=len(a)
            files.append(dict(file=p.name,rows=len(a),split=sp,sha256=sha(p)))
        fields=dict(source_campaign_sha256=sha(campaign)) if s=='broad' else dict(teacher_net_sha256=cfg['net_sha256'],teacher_engine_sha256=cfg['engine_sha256'],teacher_score_field='score_cp')
        save(dest/'manifest.json',dict(schema=1,format='BTDATA1',record_bytes=32,files=files,rows=counts,**fields))
    args=dict(broad=t/'broad',targeted=t/'targeted',campaign=campaign,exclude=excludes,out=t/'out',total=100,same_teacher_confirmed=True,exclusive_cpu_confirmed=True)
    rep=build(**args);assert rep['train_source_rows']=={'broad':85,'targeted':15}
    keys={};games={}
    for sp in ('train','validation'):
        a=np.concatenate([np.fromfile(t/'out'/e['file'],dtype=ROW) for e in rep['files'] if e['split']==sp])
        raw=a.view('u1').reshape(-1,32);keys[sp]={bytes(r[:24])+bytes(r[27:28]) for r in raw}
        games[sp]=set(a['game']);assert len(keys[sp])==len(a)
        if sp=='train':assert (a['game']>=BIT).sum()==15 and len(a)==100
    assert not keys['train']&keys['validation'] and not games['train']&games['validation']
    ex={bytes.fromhex(l) for l in excludes.read_text().splitlines() if l.strip()}
    assert not ex&(keys['train']|keys['validation'])
    # Wrong teacher fails before allocating output.
    p=t/'targeted'/'manifest.json';bad=json.loads(p.read_text());bad['teacher_net_sha256']='0'*64;p.write_text(json.dumps(bad))
    args['out']=t/'bad'
    try:build(**args);raise AssertionError('wrong teacher accepted')
    except ValueError as e:assert 'provenance' in str(e)
    assert not args['out'].exists()
print('PASS: exact 85/15 mix, distinct keys, game separation, holdout exclusion, wrong teacher rejection')
