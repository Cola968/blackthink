"""Synthetic tensor/zero-init backward only, no optimizer or real data."""
import importlib.util,pathlib,torch,sys
p=pathlib.Path(__file__).parent
k=p.parent/'kz-g3/tools/ram72/nnue-kz-lite'
sys.path.insert(0,str(k))
import test_torch_kz as t
import train_kz as K
spec=importlib.util.spec_from_file_location('a4_control',p/'g3-trainer-pinned/train_a4.py');A=importlib.util.module_from_spec(spec);spec.loader.exec_module(A)
base=A.Net(768,7);candidate=K.Net(768,7)
x=candidate.load_state_dict(base.state_dict(),strict=False);assert x.missing_keys==['kz'] and x.unexpected_keys==[] and torch.count_nonzero(candidate.kz)==0
raw=t.a
ctl=A.decode(raw);new=K.decode(raw);assert all(torch.equal(x,y) for x,y in zip(ctl,new[:6]))
with torch.no_grad():assert torch.equal(base(*ctl[:4]),candidate(*new[:4],new[-1]))
K.loss_of(candidate,raw,0.).backward();assert candidate.kz.grad is not None and torch.isfinite(candidate.kz.grad).all()
print('PASS KZ exact control tensors, zero output bit equality and finite gradient; no optimizer step')
