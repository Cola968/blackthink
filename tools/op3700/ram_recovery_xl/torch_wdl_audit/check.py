import torch,numpy as np,math,itertools,json,chess,xl,train_a4 as A,wdl_rule as R
torch.set_num_threads(1)
def pack(fen,cp,wdl,gid):
 b=chess.Board(fen); assert b.is_valid()
 out=bytearray(32); pieces=sorted(b.piece_map().items())
 out[:8]=sum(1<<p[0] for p in pieces).to_bytes(8,'little')
 for j,(_,p) in enumerate(pieces):out[8+j//2]|=(p.piece_type-1+(0 if p.color else 6))<<(4*(j%2))
 out[24:26]=int(cp).to_bytes(2,'little',signed=True);out[26]=wdl;out[27]=0 if b.turn else 1;out[28:32]=gid.to_bytes(4,'little')
 return list(out)
fens=[chess.STARTING_FEN,'rnbqkbnr/pppppppp/8/8/8/4P3/PPPP1PPP/RNBQKBNR b KQkq - 0 1','8/8/8/3k4/8/4K3/4R3/8 w - - 0 1','8/8/8/3k4/8/4K3/4R3/8 b - - 0 1']
# Third illegal? rook gives check if along e-file only, kings e3/d5 distance2; either side valid.
cases=list(itertools.product(range(256),range(16),range(2)))
rows=torch.tensor([pack(fens[stm],(-32768,32767,0,400,-400)[(wdl+hi)%5],wdl,hi<<28|1) for wdl,hi,stm in cases],dtype=torch.uint8)
cp=torch.tensor([(-32768,32767,0,400,-400)[(wdl+hi)%5] for wdl,hi,stm in cases],dtype=torch.float32)
exp_p=torch.tensor([1/(1+math.exp(-v/400)) for v in cp.tolist()]); exp_w=torch.tensor([(wdl&3)/2 for wdl,hi,stm in cases]); exp_mask=torch.tensor([wdl in (0,1,2,16,17,18) and hi!=12 for wdl,hi,stm in cases])
report={'torch':torch.__version__,'fixture_rows':len(rows),'accepted_by_rule':int(exp_mask.sum()),'dtypes':{}}
for dtype in (torch.uint8,torch.long):
 t,w,ok=xl.target(rows.to(dtype));assert torch.equal(ok,exp_mask); assert torch.equal(w,exp_w); assert torch.allclose(t,exp_p,atol=1e-7)
 g={}
 logits=torch.linspace(-2,2,len(rows)).requires_grad_()
 for lam in (0.,.15,1.):
  target=torch.where(ok,t*(1-lam)+w*lam,t); exp=torch.where(exp_mask,exp_p*(1-lam)+exp_w*lam,exp_p)
  assert torch.allclose(target,exp,atol=1e-7)
  p=logits.sigmoid();loss=((p-target)**2).sum()/len(rows);deriv=torch.autograd.grad(loss,logits)[0]; manual=2*(p.detach()-exp)*p.detach()*(1-p.detach())/len(rows)
  assert torch.allclose(deriv,manual,atol=1e-10)
  g[str(lam)]=deriv
 assert torch.equal(g['0.0'][~ok],g['1.0'][~ok]); assert torch.equal(g['0.0'][~ok],g['0.15'][~ok])
 report['dtypes'][str(dtype)]={'target_and_gradient_pass':True,'unknown_grad_invariant':True}
# CP-only complete label byte/GID permutation exact gradient equality.
t,w,ok=xl.target(rows); changed=rows.clone();changed[:,26]=255-changed[:,26];changed[:,31]^=0xf0
tt,ww,oo=xl.target(changed)
def grad(t,w,ok):
 z=torch.linspace(-2,2,len(t)).requires_grad_();y=torch.where(ok,t*(1-0.)+w*0.,t);return torch.autograd.grad(((z.sigmoid()-y)**2).mean(),z)[0]
assert torch.equal(grad(t,w,ok),grad(tt,ww,oo)); report['cp_only_exact_gradient_invariance']=True
# exact exam cross-entropy incl natural+adjudicated, unknown and 0xC excluded
rows2=torch.tensor([pack(fens[0],100,x,gid) for x,gid in [(2,0xd0000001),(0,0xd0000002),(17,0xd0000003),(18,0xd0000004),(255,0xd0000005),(2,0xc0000001)]],dtype=torch.uint8)
pred=torch.tensor([.8,.7,.03,.9,.99,.99]);result=xl.score(pred,rows2,True)
def bce(p,w):return -(w*math.log(p)+(1-w)*math.log(1-p))
expected=sum(bce(p,w) for p,w in zip(pred[:4].tolist(),[1,0,.5,1]))/4
assert result['results']==4 and abs(result['logloss'][0]-expected)<1e-6
report['exam_all']=result;report['natural_only_expected_bce']=sum(bce(p,w) for p,w in zip(pred[:2].tolist(),[1,0]))/2
assert xl.score(pred,rows2,False)['results']==0
for name in ['raw-w-001.btd','raw-t-001.btd','raw-d-001.btd','t03.btd']:
 a=rows2.clone(); R.mark(a,name);report.setdefault('renaming',{})[name]={'known_after_mark':int(R.known(a).sum()),'valued':xl.valued(name),'exam_results':xl.score(pred,rows2,xl.valued(name))['results']}
assert report['renaming']['t03.btd']['known_after_mark']==4
# sparse valid bootstrap may emit 0 when zero sampled valid blocks.
sparse=torch.tensor([pack(fens[0],100,255 if i else 2,0xd0000001+i) for i in range(400)],dtype=torch.uint8)
s=xl.score(torch.full((400,),.2),sparse,True);assert s['logloss'][0]>1 and s['logloss'][1]==0.;report['sparse_bootstrap']=s
# Actual net output shape, inference-only proof that changing label metadata alone doesn't move network predictions.
rs=torch.tensor([pack(f,100,w,0xd0000000+i) for i,f in enumerate(fens) for w in (0,1,2,16,17,18,255)],dtype=torch.uint8)
with torch.no_grad():
 for name in ('ctl768','graph','tform'):
  net=xl.make(name);net.eval(); out=xl.run(net,rs); assert out.shape==(len(rs),) and torch.isfinite(out).all(); delta=float((out.reshape(-1,7)-out.reshape(-1,7)[:,:1]).abs().max()); assert delta<=1e-6;report.setdefault('forward_label_invariance',{})[name]={'shape':list(out.shape),'max_delta':delta};del net
print(json.dumps(report,indent=2))
