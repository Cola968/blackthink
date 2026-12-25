"""E064 prospective technical-only exact pair-cancellation initialization.
Pairs have identical FT+bias, opposing output weights, so for *any* position
and bucket the pair contributes x²w+x²(-w)=0 separately in each perspective.
No training started; prior fresh-only, V10 and Champion conditions unchanged.
"""
from pathlib import Path
import sys,hashlib,json,numpy as np,torch
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P.parent/'tools'));import nnue_export as ex,nnue_train as nt
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
original=P/'A3-INIT-EXACT.bnn';assert sha(original)=='1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9'
q=ex.read_btnn(original);assert (q.arch,q.hidden,q.scheme)==(3,512,1);engine=P.parent/'blackthink-wide-v3';assert sha(engine)=='ff341b49ecd0dc217660427c080728639f8fb0492476b67ce81de584886eb838'
torch.set_num_threads(1);fs=(P/'NEW-DEVVAL-Q3-FENS.txt').read_text().splitlines();base=[ex.ref_cp_fen(q,f)for f in fs];out=P/'PAIR-NEUTRAL-TECHNICAL';out.mkdir(exist_ok=True)
reports=[]
for H in (768,1024):
 rng=np.random.default_rng(20261225);pairs=(H-512)//2
 # Same sequence per width up to H768 prefix, diverse but identical within a pair.
 pairft=rng.integers(-2,3,(pairs,q.nf),dtype=np.int16).T
 ft=np.zeros((q.nf,H),np.int64);ft[:,:512]=q.w0[:q.nf];ft[:,512:]=np.repeat(pairft,2,axis=1)
 bias=np.full(H,128,np.int64);bias[:512]=q.b0
 w1=np.zeros((8,2*H),np.int64);w1[:,:512]=q.w1[:,:512];w1[:,H:H+512]=q.w1[:,512:]
 for st in (0,H):
  s=rng.choice([-2,2],(8,pairs));w1[:,st+512:st+H:2]=s;w1[:,st+513:st+H:2]=-s
 n=ex.QNet(ft,bias,w1,q.b1.copy(),q.provenance,scheme=1,arch=3);n.check_bounds()
 assert np.array_equal(n.w0[:,512::2],n.w0[:,513::2]) and np.array_equal(n.b0[512::2],n.b0[513::2])
 for st in (0,H):assert np.array_equal(n.w1[:,st+512:st+H:2],-n.w1[:,st+513:st+H:2])
 f=out/f'TECHNICAL-PAIR-NEUTRAL-H{H}.bnn';ex.write_btnn(n,f);read=ex.read_btnn(f);assert all(ex.ref_cp_fen(read,p)==x==ex.engine_eval(engine,f,p)for p,x in zip(fs,base))
 # Check nonzero opposite input gradients through fake-quant/SCReLU on a bounded synthetic record independent of training.
 w=lambda a,s:torch.from_numpy(a.astype(np.float64)/s).float()
 model=nt.BTNet(H,79,qat=True,arch=3,scheme=1);model.load_state_dict({'ft.weight':w(n.w0,ex.QA),'b0':w(n.b0,ex.QA),'w1':w(n.w1,ex.QB),'b1':w(n.b1,ex.QA*ex.QA*ex.QB)})
 st=torch.tensor([[10,40,70,100]],dtype=torch.long);ns=torch.tensor([[20,50,80,110]],dtype=torch.long);bucket=torch.tensor([0],dtype=torch.long);model(st,ns,bucket).sum().backward()
 grad=model.ft.weight.grad[10,512:].detach().numpy();assert np.all(grad[::2]!=0) and np.array_equal(grad[::2],-grad[1::2])
 reports.append(dict(width=H,pairs=pairs,initial_new_output_nonzero=int(np.count_nonzero(n.w1[:,512:H])+np.count_nonzero(n.w1[:,H+512:])),exact_all_position_pair_cancellation=True,integer_and_cpp_16=16,synthetic_nonzero_opposite_input_gradients=pairs,bnn_sha256=sha(f),max_added_ft_abs=2,added_bias=128,added_output_abs=2))
 print(reports[-1],flush=True)
(out/'PRELIMINARY-TECHNICAL-REPORT.json').write_text(json.dumps(dict(scope='technical neutral algebra/engine synthetic gradient only; no training or candidate, not E062/Champion',source_sha256=sha(original),engine_sha256=sha(engine),reports=reports),indent=2)+'\n')
