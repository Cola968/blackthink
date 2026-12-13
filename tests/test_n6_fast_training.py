"""Owner-host parity and short timing gate (CPU by default; CUDA explicitly)."""
import argparse,sys,time
from pathlib import Path
import numpy as np
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import nnue_train as nt
import nnue_export as ne

def records(n=512):
    # Legal sparse positions: black king h8, white king a1, white pawn d4.
    out=np.zeros((n,32),dtype=np.uint8)
    out[:,0]=1;out[:,3]=8;out[:,7]=128
    out[:,8]=5 # white king then white pawn (nibble zero)
    out[:,9]=11 # black king
    out[:,24]=np.arange(n,dtype=np.uint16)%100
    out[:,26]=np.arange(n)%3;out[:,27]=np.arange(n)%2
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cuda",action="store_true")
    p.add_argument("--exclusive-cpu-confirmed",action="store_true")
    p.add_argument("--owner-approved-gpu",action="store_true")
    a=p.parse_args()
    if a.cuda and not (a.exclusive_cpu_confirmed and a.owner_approved_gpu):
        p.error("CUDA needs explicit approval and exclusive CPU")
    torch.set_num_threads(2)
    if a.cuda and not torch.cuda.is_available():raise RuntimeError("CUDA unavailable")
    dev=torch.device("cuda" if a.cuda else "cpu")
    val=records()
    rec=torch.from_numpy(val).to(dev)
    def sync():
        if a.cuda:torch.cuda.synchronize()
    for arch,scheme,residual in ((1,0,False),(2,1,False),(2,1,True)):
        net=nt.BTNet(256,6,qat=True,arch=arch,scheme=scheme,residual=residual).to(dev)
        full=nt.decode(rec,arch,scheme)
        reduced=nt.decode(rec,arch,scheme,need_classical=residual)
        assert all(torch.equal(v,full[k]) for k,v in reduced.items())
        assert torch.equal(nt.loss_of(net,full,.15),nt.loss_of(net,reduced,.15))
        # Verify loss and gradients with identical weights and inputs.
        def grads(d):
            net.zero_grad(set_to_none=True); nt.loss_of(net,d,.15).backward()
            return [x.grad.detach().clone() for x in net.parameters()]
        g1,g2=grads(full),grads(reduced)
        assert all(torch.allclose(x,y,rtol=1e-6,atol=1e-8) for x,y in zip(g1,g2))
        with torch.no_grad():
            assert torch.equal(nt.loss_of(net,full,.15),nt.loss_of(net,full,.15,net.grid_params()))
        for mode in (True,residual):
            sync();t=time.perf_counter()
            for _ in range(20):nt.decode(rec,arch,scheme,need_classical=mode)
            sync();print("decode",arch,scheme,residual,mode,round(time.perf_counter()-t,4))
        net=net.cpu();q=ne.quantise(net.state_dict(),scheme=scheme)
        resid=lambda d:d["classical"].double() if residual else 0
        baseline={
          "fidelity_export_grid":ne.float_vs_quantised(net,q,val,limit=256,batch=64,forward="grid"),
          "float_vs_quantised_validation":ne.float_vs_quantised(net,q,val,limit=256,batch=64,forward="plain"),
          "integer_val_score_mse":ne.score_mse(val,lambda d:ne.quantised_cp_batch(q,d).double()+resid(d),limit=512,batch=64,arch=arch,scheme=scheme),
          "plain_float_val_score_mse":ne.score_mse(val,lambda d:net(d["f_stm"],d["f_nstm"],d["bucket"],qat=False).double()*ne.SCALE+resid(d),limit=512,batch=64,arch=arch,scheme=scheme)}
        quick=ne.export_metrics_single_pass(net,q,val,256,512,64)
        assert quick==baseline,(quick,baseline)
    print("PASS trainer decoder, loss/gradient, QAT-grid and all Q3 metric parity")

if __name__=="__main__":main()
