#!/usr/bin/env python3
"""Mini learnability test (diagnostic only, never a release path; no .bnn is written).
Overfit a tiny set (train rows from the current human pack, validation from game-disjoint rows) and record per step:
loss, grad norms (new vs frozen part), weight movement (float and integer-grid), float/grid/integer evaluation changes.
usage: n6_learnability.py selection labels.jsonl init.pt out.json [n_train n_val steps]"""
import sys,json,copy
from pathlib import Path
import numpy as np,torch
sys.path.insert(0,str(Path(__file__).parent))
import nnue_train as nt
from nnue_export import quantise,quantised_cp_batch
from n6_human_pack import load_selection
from nnue_pack import pack_board,WDL_UNKNOWN
import chess
sel,labs,init,out=Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]),Path(sys.argv[4])
NT=int(sys.argv[5]) if len(sys.argv)>5 else 2048;NV=int(sys.argv[6]) if len(sys.argv)>6 else 1024;STEPS=int(sys.argv[7]) if len(sys.argv)>7 else 300
dev=torch.device("cuda");torch.use_deterministic_algorithms(True);import os
m,rows,games=load_selection(sel);byid={r["id"]:r for r in rows}
L=[json.loads(l) for l in open(labs)];L=[r for r in L if r["40000"]["why"]=="accepted" and r["400000"]["why"]=="accepted"]
def rec(r,budget):
    row=byid[r["id"]];b=chess.Board(row["fen"])
    return np.frombuffer(pack_board(b,r[str(budget)]["score_cp"],row["wdl"],row["game_index"]),dtype=np.uint8)
tr=[r for r in L if r["split"]=="train"][:NT];va=[r for r in L if r["split"]=="validation"][:NV]
assert len(tr)==NT and len(va)==NV
TR=torch.from_numpy(np.stack([rec(r,400000) for r in tr])).to(dev);VA=torch.from_numpy(np.stack([rec(r,400000) for r in va])).to(dev)
S=torch.load(init,map_location="cpu",weights_only=True);H=512;W=256
def mk(qat):
    n=nt.BTNet(H,6,qat=qat,arch=2,scheme=1).to(dev);n.load_state_dict(S["model"],strict=True);return n
def evals(net,data):
    d=nt.decode(data,2,1,need_classical=False)
    with torch.no_grad():
        p=net(d["f_stm"],d["f_nstm"],d["bucket"],qat=False).double()*nt.SCALE
        g=net(d["f_stm"],d["f_nstm"],d["bucket"],qat=True).double()*nt.SCALE
        q=quantise({k:v for k,v in zip(("ft.weight","b0","w1","b1"),(net.ft.weight,net.b0,net.w1,net.b1))},1)
        i=quantised_cp_batch(q,{k:v.cpu() for k,v in d.items() if k in ("f_stm","f_nstm","bucket")}).double().to(p.device)
        y=d["score"].double()
        sc=lambda x:float(((torch.sigmoid(x/nt.SCALE)-torch.sigmoid(y/nt.SCALE))**2).mean())
    return p,g,i,sc(p),sc(g),sc(i),y
def run(name,qat,frozen,anchor,lr,steps=STEPS):
    torch.manual_seed(6);net=mk(qat);init_state={k:v.detach().clone() for k,v in net.state_dict().items()}
    fz=nt.FrozenTeacherPrefix(net,W,S["model"]) if frozen else None
    params=[net.ft.weight,net.b0,net.w1,net.b1];opt=torch.optim.AdamW(params,lr=lr,weight_decay=0.0)
    d=nt.decode(TR,2,1,need_classical=False)
    p0,g0,i0,*_=evals(net,VA);log=[]
    P0=[p.detach().clone() for p in params]
    def newmask_norm(ts,fn):return float(sum((fn(t)**2).sum() for t in ts)**.5)
    for step in range(steps+1):
        if step%25==0 or step==steps:
            p,g,i,mp,mg,mi,y=evals(net,VA);ptr,gtr,itr,mpt,mgt,mit,_=evals(net,TR)
            k0=torch.round(P0[0].double()*nt.QA);k1=torch.round(net.ft.weight.detach().double()*nt.QA)
            log.append({"step":step,"val_mse_float":mp,"val_mse_grid":mg,"val_mse_int":mi,"train_mse_float":mpt,"train_mse_grid":mgt,"train_mse_int":mit,
                "val_int_change_vs_init_mean_abs_cp":float((i-i0).abs().mean()),"val_float_change_vs_init_mean_abs_cp":float((p-p0).abs().mean()),
                "val_grid_vs_int_mean_abs_cp":float((g-i).abs().mean()),"val_plain_vs_int_mean_abs_cp":float((p-i).abs().mean()),
                "ft_int_cells_changed_new":int((k0[:,W:]!=k1[:,W:]).sum()),"ft_int_cells_changed_frozen":int((k0[:,:W]!=k1[:,:W]).sum()),
                "dW_new_ft":float((net.ft.weight.detach()[:,W:]-P0[0][:,W:]).norm()),"dW_new_w1":float((net.w1.detach()[:,W:H]-P0[2][:,W:H]).norm()+(net.w1.detach()[:,H+W:]-P0[2][:,H+W:]).norm()),
                "dW_frozen_max":float((net.ft.weight.detach()[:,:W]-P0[0][:,:W]).abs().max())})
        if step==steps:break
        opt.zero_grad(set_to_none=True)
        loss=nt.teacher_anchored_loss(net,d,0.0,W,anchor) if (frozen and anchor>0) else nt.loss_of(net,d,0.0)
        loss.backward()
        g_ft=net.ft.weight.grad;g_new=float((g_ft[:,W:]**2).sum()**.5);g_fro=float((g_ft[:,:W]**2).sum()**.5)
        g_w1=float((net.w1.grad**2).sum()**.5);g_all=float(sum((p.grad**2).sum() for p in params)**.5)
        if fz:fz.mask_grads()
        opt.step();net.clip_()
        if fz:fz.restore()
        if step%25==0:log[-1].update({"train_loss":float(loss),"gradnorm_ft_new":g_new,"gradnorm_ft_frozen_before_mask":g_fro,"gradnorm_w1":g_w1,"gradnorm_total":g_all})
    if fz:fz.verify()
    return {"name":name,"qat":qat,"frozen_prefix":frozen,"anchor":anchor,"lr":lr,"steps":steps,"log":log}
res={"n_train":NT,"n_val":NV,"init_sha_note":str(init),"runs":[]}
# init checks
n0=mk(True);p,g,i,*_=evals(n0,VA)
res["init"]={"plain_vs_grid_mean_abs_cp":float((p-g).abs().mean()),"grid_vs_int_mean_abs_cp":float((g-i).abs().mean()),"plain_vs_int_mean_abs_cp":float((p-i).abs().mean())}
for cfg in (("A_frozen_QAT_anchor0_lr1e-3",True,True,0.0,1e-3),("A2_frozen_QAT_anchor0_lr1e-2",True,True,0.0,1e-2),("A3_frozen_QAT_anchor0_lr1e-4",True,True,0.0,1e-4),
            ("B_frozen_QAT_anchor.25_lr1e-3",True,True,0.25,1e-3),("C_frozen_float_lr1e-3",False,True,0.0,1e-3),
            ("D_unfrozen_QAT_lr1e-3",True,False,0.0,1e-3),("E_unfrozen_float_lr1e-3",False,False,0.0,1e-3)):
    r=run(*cfg);res["runs"].append(r);f,l=r["log"][0],r["log"][-1]
    print(r["name"],"train_mse(grid) %.6f -> %.6f  float %.6f -> %.6f  val_grid %.6f -> %.6f  int %.6f -> %.6f  dW_new_ft %.4f  int_cells_new %d  frozen_changed %d  gradnew %.3e"%(
        f["train_mse_grid"],l["train_mse_grid"],f["train_mse_float"],l["train_mse_float"],f["val_mse_grid"],l["val_mse_grid"],f["val_mse_int"],l["val_mse_int"],l["dW_new_ft"],l["ft_int_cells_changed_new"],l["ft_int_cells_changed_frozen"],r["log"][0].get("gradnorm_ft_new",float("nan"))),flush=True)
out.write_text(json.dumps(res,indent=1))
