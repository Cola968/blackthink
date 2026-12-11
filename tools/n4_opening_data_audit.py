#!/usr/bin/env python3
"""Hash-bound opening coverage and WDL audit of raw own games and BTDATA1.
Exact UCI prefixes, not ECO classification (transpositions are not merged).
Read-only; reports generation vs retained training rows, not playing strength.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import numpy as np

DTYPE = np.dtype([('board','V24'),('cp','<i2'),('wdl','u1'),('stm','u1'),('game','<u4')])
MOVE = re.compile(r'[a-h][1-8][a-h][1-8][qrbn]?\Z')
RESULT = {'1-0':2, '0-1':0, '1/2-1/2':1, '*':255}
SPLITS = ('train','validation')

def sha(raw): return hashlib.sha256(raw).hexdigest()
def canonical(x): return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True)+'\n').encode()
def prefix(moves,n): return ' '.join(moves[:n]) if len(moves)>=n else '<short>'
def summary(c):
    n=sum(c.values()); p=[v/n for v in c.values() if v] if n else []
    return {'total':n,'distinct':len(p),'entropy_bits':-sum(v*math.log2(v) for v in p),
            'top': [{'prefix':k,'count':v,'fraction':v/n} for k,v in c.most_common(30)]}

def audit(raw_root, exported, pack=None, training_config=None):
    source=Path(raw_root); exp=Path(exported); config_raw=(source/'config.json').read_bytes(); cfg=json.loads(config_raw)
    exp_raw=(exp/'manifest.json').read_bytes(); em=json.loads(exp_raw)
    config_hash=sha(canonical(cfg))
    if em.get('source_config_sha256')!=config_hash or em.get('source_config')!=cfg: raise ValueError('raw configuration does not match export')
    games=em['games']; ids=[]; white=[]; families=[]; generated={1:Counter(),2:Counter(),4:Counter()}
    result_counts=Counter()
    for g in games:
        idx=g['index']
        if type(idx) is not int or not 0<=idx<=2**32-1: raise ValueError('invalid game index')
        blob=(source/'games'/f'{idx:09d}.json').read_bytes()
        if sha(blob)!=g['sha256']: raise ValueError(f'game hash mismatch {idx}')
        r=json.loads(blob); moves=r['moves']; outcome=r['result']
        if r['index']!=idx or r['config_sha256']!=config_hash or outcome not in RESULT: raise ValueError(f'game metadata mismatch {idx}')
        if not isinstance(moves,list) or any(not isinstance(m,str) or not MOVE.fullmatch(m) for m in moves[:4]): raise ValueError('invalid opening syntax')
        ids.append(idx); white.append(RESULT[outcome]); families.append(tuple(prefix(moves,n) for n in generated))
        for n in generated: generated[n][prefix(moves,n)]+=1
        result_counts[outcome]+=1
    if not ids or len(set(ids))!=len(ids): raise ValueError('no games or duplicate game IDs')
    order=np.argsort(np.asarray(ids,dtype=np.uint32)); ids=np.asarray(ids,dtype=np.uint32)[order]; white=np.asarray(white,dtype=np.uint8)[order]
    # Compact integer codes for opening prefixes, one per game, not one per training row.
    vocab={}; codes={}
    for col,n in enumerate(generated):
        vocab[n]=sorted(generated[n]); lookup={s:i for i,s in enumerate(vocab[n])}
        codes[n]=np.asarray([lookup[f[col]] for f in families],dtype=np.int32)[order]
    report={'source_config_sha256':config_hash,'export_manifest_sha256':sha(exp_raw),'games':len(ids),'random_plies':cfg['random_plies'],
            'generated_results':dict(result_counts),'generated_prefixes':{str(n):summary(c) for n,c in generated.items()},
            'note':'Prefixes are move-order categories, not ECO. The raw game manifest is verified; this does not replay game legality or verify D1-D6.'}
    if pack is not None:
        root=Path(pack); pack_raw=(root/'manifest.json').read_bytes(); pm=json.loads(pack_raw)
        if (pm.get('schema'),pm.get('format'),pm.get('record_bytes'))!=(1,'BTDATA1',32): raise ValueError('unsupported pack')
        if pm.get('source_manifest_sha256')!=sha(exp_raw): raise ValueError('pack provenance mismatch; merged/reindexed packs need explicit mapping')
        files=pm['files']; names=[f['file'] for f in files]
        if len(set(names))!=len(names) or set(names)!={p.name for p in root.glob('*.btd')}: raise ValueError('shard set mismatch')
        seen={s:np.zeros(len(ids),dtype=np.bool_) for s in SPLITS}; stats={}
        for split in SPLITS:
            totals={n:np.zeros(len(vocab[n]),dtype=np.int64) for n in generated}; by_wdl=np.zeros((len(vocab[2]),4),dtype=np.int64); total=0
            for e in files:
                if e['split'] not in SPLITS or Path(e['file']).name!=e['file']: raise ValueError('invalid shard metadata')
                if e['split']!=split: continue
                count=0; h=hashlib.sha256()
                with (root/e['file']).open('rb') as f:
                    while block:=f.read(32*262144):
                        h.update(block)
                        if len(block)%32: raise ValueError('truncated record')
                        a=np.frombuffer(block,dtype=DTYPE); ix=np.searchsorted(ids,a['game'])
                        if np.any(ix>=len(ids)) or np.any(ids[ix]!=a['game']): raise ValueError('unknown packed game index')
                        if np.any(a['stm']>1): raise ValueError('invalid side to move')
                        expected=np.where(white[ix]==255,255,np.where(a['stm']==0,white[ix],2-white[ix]))
                        if np.any(a['wdl']!=expected): raise ValueError('WDL differs from source game result / perspective')
                        seen[split][ix]=True
                        for n in generated: totals[n]+=np.bincount(codes[n][ix],minlength=len(vocab[n]))
                        w=np.where(a['wdl']==255,3,a['wdl']).astype(np.int32)
                        by_wdl+=np.bincount(codes[2][ix]*4+w,minlength=len(vocab[2])*4).reshape(-1,4)
                        count+=len(a)
                if h.hexdigest()!=e['sha256'] or count!=e['rows']: raise ValueError('shard checksum / row count mismatch')
                total+=count
            if total!=pm['rows'][split] or not total: raise ValueError('split row count mismatch or empty split')
            game_counts={n:np.bincount(codes[n][seen[split]],minlength=len(vocab[n])) for n in generated}
            stats[split]={'rows':total,'games':int(seen[split].sum()),'row_prefixes':{},'game_prefixes':{},'wdl_loss_draw_win_unknown':by_wdl.sum(axis=0).tolist()}
            for n in generated:
                stats[split]['row_prefixes'][str(n)]=summary(Counter({k:int(v) for k,v in zip(vocab[n],totals[n]) if v}))
                stats[split]['game_prefixes'][str(n)]=summary(Counter({k:int(v) for k,v in zip(vocab[n],game_counts[n]) if v}))
            stats[split]['first_pair_wdl']={k:v.tolist() for k,v in zip(vocab[2],by_wdl) if v.sum()}
            stats[split]['known_wdl_fraction']=1-int(by_wdl[:,3].sum())/total
        if np.any(seen['train'] & seen['validation']): raise ValueError('game split leakage')
        if (root/'manifest.json').read_bytes()!=pack_raw: raise ValueError('pack manifest changed')
        report.update(pack_manifest_sha256=sha(pack_raw),splits=stats)
    if training_config is not None:
        tcraw=Path(training_config).read_bytes(); tc=json.loads(tcraw)
        lam=tc.get('lambda')
        if not isinstance(lam,(int,float)) or not 0<=lam<=1: raise ValueError('missing or invalid trainer lambda')
        report['training_config']={'sha256':sha(tcraw),'wdl_lambda':lam,'binding':'config only; not verified against checkpoint'}
        if 'splits' in report:
            if tc.get('pack_manifest_sha256')!=report['pack_manifest_sha256']:
                raise ValueError('trainer config / pack manifest mismatch')
            report['training_config']['binding']='pack manifest matches; checkpoint not verified'
            if not tc.get('train_shard_limit'):
                report['training_config']['effective_full_pack_wdl_weight']=lam*report['splits']['train']['known_wdl_fraction']
    if (source/'config.json').read_bytes()!=config_raw or (exp/'manifest.json').read_bytes()!=exp_raw: raise ValueError('source metadata changed')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--raw',required=True); p.add_argument('--export',required=True); p.add_argument('--pack'); p.add_argument('--training-config'); p.add_argument('--out',required=True,type=Path); a=p.parse_args()
    if a.out.exists(): p.error('refusing to overwrite report')
    r=audit(a.raw,a.export,a.pack,a.training_config)
    with a.out.open('x',encoding='utf-8') as f: json.dump(r,f,indent=2); f.write('\n')
if __name__=='__main__': main()
