#!/usr/bin/env python3
"""Read-only arithmetic audit of pinned actual LR schedule; no Torch/train/data access."""
import argparse, ast, hashlib, json, math
from pathlib import Path

def load(p):
    src=p.read_bytes(); tree=ast.parse(src)
    names={'lr_at','lr_scaled'}
    subset=ast.Module(body=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in names],type_ignores=[])
    ns={'math':math}; exec(compile(subset,str(p),'exec'),ns)
    assert names.issubset(ns)
    return hashlib.sha256(src).hexdigest(),ns['lr_scaled'],tree

def main():
    p=argparse.ArgumentParser(); p.add_argument('source',type=Path);p.add_argument('claude',type=Path);a=p.parse_args()
    v,lr,tree=load(a.source); c,other,_=load(a.claude)
    rows=262144; records=[]
    for batch,epochs in [(4096,1),(4096,4),(2048,4),(1024,4),(4096,8)]:
        assert rows%batch==0
        steps=rows//batch*epochs; per=rows//batch
        for base in [1e-5,2e-5,3e-5]:
            for warmup in [0,16]:
                values=[lr(i,steps,base,.1,warmup) for i in range(steps)]
                assert values==[other(i,steps,base,.1,warmup) for i in range(steps)]
                assert min(values)>0 and max(values)<=base
                prefixes={str(e):{'steps':per*e,'exposures':rows*e,'sum_lr':math.fsum(values[:per*e]),'end_lr':values[per*e-1]} for e in [1,2,4,8] if e<=epochs}
                records.append({'batch':batch,'epochs':epochs,'base_lr':base,'warmup_steps':warmup,'final_ratio':.1,'steps':steps,'exposures':rows*epochs,'sum_lr':math.fsum(values),'prefixes':prefixes})
    def get(b,e,l,w=0):return next(r for r in records if (r['batch'],r['epochs'],r['base_lr'],r['warmup_steps'])==(b,e,l,w))
    assert get(4096,1,2e-5)['sum_lr']<get(4096,4,2e-5)['prefixes']['1']['sum_lr']
    assert get(4096,4,2e-5)['exposures']==get(1024,4,2e-5)['exposures']
    assert get(1024,4,2e-5)['steps']==4*get(4096,4,2e-5)['steps']
    equalization={str(b):2e-5*get(4096,4,2e-5)['sum_lr']/get(b,4,2e-5)['sum_lr'] for b in [2048,1024]}
    for b in [2048,1024]:
        steps=get(b,4,2e-5)['steps']; matching=math.fsum(lr(i,steps,equalization[str(b)],.1,0) for i in range(steps))
        assert abs(matching-get(4096,4,2e-5)['sum_lr'])<1e-15
    print(json.dumps({'classification':'ARITHMETIC_ONLY_NO_TRAINING','source_v10_sha256':v,'source_claude_sha256':c,'hypothetical_train_rows':rows,'proposed_dev_rows':8192,'no_actual_rows_read':True,'records':records,'nominal_sum_lr_equalization_not_adamw_equivalence':equalization,'tested':'30 schedules exact cross-source equality, prefix and nominal-integral confound checks'},sort_keys=True,indent=2))
if __name__=='__main__':main()
