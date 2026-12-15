"""Read-only comparison of trusted original float checkpoint -> QAT grid -> exact exported BTNN.
Run on owner host with the ORIGINAL trainer checkout and PyTorch. No training/GPU.
"""
import argparse,csv,hashlib,json,sys
from pathlib import Path
import numpy as np
from n6_training_reference import Net,pack_fen,sha

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',required=True,type=Path);p.add_argument('--checkpoint',default='checkpoint.pt')
    p.add_argument('--trainer-dir',required=True,type=Path);p.add_argument('--net',required=True,type=Path)
    p.add_argument('--probe',required=True,type=Path);p.add_argument('--cases',required=True,type=Path);p.add_argument('--out',required=True,type=Path)
    a=p.parse_args()
    import torch
    torch.set_num_threads(1)
    sys.path.insert(0,str(a.trainer_dir.resolve()))
    import nnue_train as nt
    cfg=json.loads((a.run/'config.json').read_text())
    cp_path=a.run/a.checkpoint
    state=torch.load(cp_path,map_location='cpu',weights_only=True)
    net=Net(a.net)
    arch=2 if cfg.get('arch')=='BT-A2' else 1;scheme=cfg.get('bucket_scheme',0)
    if cfg.get('pack_manifest_sha256')!=net.meta['pack_manifest_sha256']:raise ValueError('checkpoint config has wrong pack provenance')
    if cfg['hidden']!=net.h or arch!=net.arch or scheme!=net.scheme:raise ValueError('checkpoint architecture differs')
    if cfg.get('residual',False):raise ValueError('residual checkpoints need separate classical-value audit')
    sd=state['model']
    assert set(sd)=={'ft.weight','b0','w1','b1'}
    # Match the original exporter, not merely its reported mean error.
    arrays=[(sd['ft.weight'][:-1],255,net.w0),(sd['b0'],255,net.b0),(sd['w1'],64,net.w1),(sd['b1'],255*255*64,net.b1)]
    weight_mismatches={str(i):int(np.count_nonzero(np.rint(t.detach().cpu().double().numpy()*q)!=w)) for i,(t,q,w) in enumerate(arrays)}
    if any(weight_mismatches.values()):
        a.out.write_text(json.dumps({'checkpoint_sha256':sha(cp_path),'network_sha256':net.meta['sha256'],'weight_mismatches':weight_mismatches,'status':'WRONG_CHECKPOINT_OR_EXPORT'},indent=2)+'\n')
        raise SystemExit('checkpoint does not reproduce the exported weights; locate exact best.pt/final export source')
    model=nt.BTNet(net.h,cfg['seed'],qat=cfg.get('qat',False),residual=False,arch=arch,scheme=scheme)
    model.load_state_dict(sd,strict=True);model.eval()
    cases={r[0]:(r[2],r[3]) for r in csv.reader(a.cases.open(),delimiter='\t')}
    rows=[r for r in csv.DictReader(a.probe.open(),delimiter='\t') if r['kind']=='root' or (r['kind']=='child' and r['idx'] in cases and r['move'] in cases[r['idx']])]
    result=[]
    with torch.no_grad():
        for i in range(0,len(rows),128):
            chunk=rows[i:i+128]
            data=np.frombuffer(b''.join(pack_fen(r['fen']) for r in chunk),dtype=np.uint8).copy().reshape(-1,32)
            dec=nt.decode(torch.from_numpy(data),arch,scheme,need_classical=False)
            x=[dec[k] for k in ('f_stm','f_nstm','bucket')]
            plain=(model(*x,qat=False).double()*400).clamp(-20000,20000).numpy()
            grid=(model(*x,qat=True).double()*400).clamp(-20000,20000).numpy()
            for r,fl,gr in zip(chunk,plain,grid):
                integer=net.eval_fen(r['fen']);cpp=int(r['score'])
                result.append({'idx':r['idx'],'kind':r['kind'],'move':r['move'],'float_plain':float(fl),'float_grid':float(gr),'integer':integer,'cpp':cpp})
    def err(k):
        x=np.abs(np.array([r[k]-r['integer'] for r in result]));return {'max_cp':float(x.max()),'mean_cp':float(x.mean()),'p99_cp':float(np.quantile(x,.99))}
    pairs=[];by={(r['idx'],r['move']):r for r in result if r['kind']=='child'}
    for idx,(g,b) in cases.items():
        good,bad=by[idx,g],by[idx,b]
        gaps={k:bad[k]-good[k] for k in ('float_plain','float_grid','integer','cpp')} # negate child POV
        pairs.append({'idx':idx,'good':g,'bad':b,'gaps_parent_pov':gaps,
                      'plain_to_integer_sign_flip':bool(np.sign(gaps['float_plain'])!=np.sign(gaps['integer']))})
    out={'checkpoint_sha256':sha(cp_path),'network_sha256':net.meta['sha256'],'trainer_sha256':sha(a.trainer_dir/'nnue_train.py'),
         'weight_mismatches':weight_mismatches,'records':len(result),'plain_error':err('float_plain'),'grid_error':err('float_grid'),
         'cpp_mismatches':sum(r['integer']!=r['cpp'] for r in result),'pairs':pairs,'float_grid_fidelity_pass':err('float_grid')['max_cp']<=1.1,
         'plain_to_integer_pair_sign_flips':sum(r['plain_to_integer_sign_flip'] for r in pairs),'rows':result}
    a.out.write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({k:v for k,v in out.items() if k!='rows'},indent=2))
    if out['cpp_mismatches'] or not out['float_grid_fidelity_pass']:raise SystemExit(1)

if __name__=='__main__':main()
