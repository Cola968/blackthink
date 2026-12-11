#!/usr/bin/env python3
"""Prepare equal-data, equal-init WDL ablation commands; never starts training.
Use a hash-qualified own pack and checkpoint, with an opening/WDL audit.
"""
import argparse
import hashlib
import json
from pathlib import Path

LAMBDAS=(0.0,0.15,0.25)
def digest(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def read(path): return json.loads(Path(path).read_text(encoding='utf-8'))

def plan(*, pack, audit, init, init_sha, reference_config, trainer, python, output_root, epochs=6, lr=1e-4, seed=2, device='cuda'):
    pack, audit, init, reference_config, trainer, python = [Path(p).resolve(strict=True) for p in (pack,audit,init,reference_config,trainer,python)]
    root=Path(output_root).resolve()
    if root.exists(): raise ValueError('output root must not exist; preserve previous runs')
    if epochs<1 or lr<=0 or seed<0 or device not in ('cuda','cpu'): raise ValueError('invalid training settings')
    pack_sha=digest(pack/'manifest.json'); audit_data=read(audit); m=read(pack/'manifest.json'); cfg=read(reference_config)
    if digest(init)!=init_sha.lower(): raise ValueError('initial checkpoint hash mismatch')
    if audit_data.get('pack_manifest_sha256')!=pack_sha: raise ValueError('audit does not bind to pack')
    if (m.get('format'),m.get('record_bytes'))!=('BTDATA1',32): raise ValueError('unsupported training pack')
    for split in ('train','validation'):
        s=audit_data['splits'][split]; w=s['wdl_loss_draw_win_unknown']; n=s['rows']
        if n!=m['rows'][split] or len(w)!=4 or any(type(x) is not int or x<0 for x in w) or sum(w)!=n or n<=0: raise ValueError('invalid WDL coverage')
        if sum(w[:3])==0: raise ValueError('no known outcomes: lambda arms would not differ')
    if cfg.get('pack_manifest_sha256')!=pack_sha: raise ValueError('reference training config does not bind to selected pack')
    if cfg.get('train_shard_limit',0): raise ValueError('reference was shard limited; do not silently change experiment population')
    if cfg.get('arch')!='BT-A2' or cfg.get('hidden')!=256 or cfg.get('bucket_scheme')!=1 or cfg.get('activation','screlu')!='screlu' or cfg.get('factorize') or cfg.get('residual') or cfg.get('qat') is not True: raise ValueError('expected N4b A2 H256 material-bucket SCReLU QAT config')
    batch=int(cfg['batch']); decay=float(cfg['weight_decay']); final=float(cfg['lr_final_ratio'])
    if batch<=0 or batch>m['rows']['train'] or not 0<final<=1 or decay<0: raise ValueError('invalid reference optimiser settings')
    common=[str(python),str(trainer),'--pack',str(pack),'--arch','2','--hidden','256','--bucket-scheme','1','--activation','screlu','--qat','--init-checkpoint',str(init),'--epochs',str(epochs),'--batch',str(batch),'--lr',str(lr),'--lr-final-ratio',str(final),'--weight-decay',str(decay),'--seed',str(seed),'--device',device,'--threads','2','--save-best']
    if device=='cuda': common+=['--owner-approved-gpu']
    arms=[]
    for lam in LAMBDAS:
        name=f'wdl-{int(lam*100):02d}'; out=str(root/name)
        arms.append({'name':name,'lambda':lam,'out':out,'argv':common+['--out',out,'--wdl-lambda',str(lam)]})
    return {'status':'PLAN_ONLY','pack_manifest_sha256':pack_sha,'audit_sha256':digest(audit),'init_checkpoint_sha256':digest(init),'reference_config_sha256':digest(reference_config),'trainer_sha256':digest(trainer),'python_sha256':digest(python),'epochs':epochs,'seed':seed,'device':device,'arms':arms,'known_wdl_fraction':{s:1-audit_data['splits'][s]['wdl_loss_draw_win_unknown'][3]/m['rows'][s] for s in ('train','validation')},'notes':['Do not execute before full D1-D6, own-label provenance, checkpoint/train-config identity and GPU resource gates.','All arms use same checkpoint weights, fresh optimiser, same seed, pack, scheduler and epoch count.','Run serially; no GPU concurrency. Compare final checkpoint at same epoch, not lowest loss across different target definitions.','Validate exported nets and use fixed-node and fixed-time paired matches against lambda=0 control and frozen B1.','A config and hash audit does not prove checkpoint contents or dataset licence; verify locally.']}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('pack','audit','init','init-sha','reference-config','trainer','python','output-root','out'): p.add_argument('--'+arg,required=True)
    p.add_argument('--epochs',type=int,default=6);p.add_argument('--lr',type=float,default=1e-4);p.add_argument('--seed',type=int,default=2);p.add_argument('--device',choices=('cuda','cpu'),default='cuda')
    a=vars(p.parse_args()); dest=Path(a.pop('out'))
    if dest.exists(): p.error('refusing to overwrite plan')
    result=plan(**a)
    with dest.open('x',encoding='utf-8') as f: json.dump(result,f,indent=2);f.write('\n')
if __name__=='__main__': main()
