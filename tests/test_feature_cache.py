import os,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from nnue_feature_cache import gate,cache_bytes,build_cache,unpack_decoded
try:
    import torch
    from nnue_train import decode,BTNet,loss_of
except ModuleNotFoundError:
    torch=None

class MemoryGate(unittest.TestCase):
    def test_exact_cost_and_reserve(self):
        self.assertEqual(cache_bytes(25_008_047),6_602_124_408)
        self.assertRaises(ValueError,gate,25_008_047,8<<30)
        self.assertEqual(gate(25_008_047,10<<30),6_602_124_408)

@unittest.skipIf(torch is None,"PyTorch unavailable")
class Parity(unittest.TestCase):
    def run_parity(self,device):
        # Actual legal BTDATA rows from python-chess, pieces sorted by square.
        import chess,random
        rng=random.Random(44);b=chess.Board();data=[]
        for i in range(96):
            rec=bytearray(32)
            rec[:8]=int(b.occupied).to_bytes(8,"little")
            for j,(_,p) in enumerate(sorted(b.piece_map().items())):
                code=(0 if p.color else 6)+p.piece_type-1
                rec[8+j//2]|=code<<(4*(j%2))
            rec[24:26]=int((i-48)*11).to_bytes(2,"little",signed=True)
            rec[26]=i%3 if i%7 else 255;rec[27]=0 if b.turn else 1
            data.append(list(rec))
            if b.is_game_over():b.reset()
            else:b.push(rng.choice(list(b.legal_moves)))
        raw=torch.tensor(data,dtype=torch.uint8,device=device)
        for arch,scheme in ((1,0),(2,0),(2,1)):
            cache=build_cache(raw,decode,arch,scheme,chunk=19)
            order=torch.tensor([90,4,0,33,7,90],device=device)
            a=decode(raw[order],arch,scheme,include_classical=False)
            d=unpack_decoded(cache[order])
            for k in a:
                self.assertEqual(a[k].dtype,d[k].dtype)
                self.assertTrue(torch.equal(a[k],d[k]),k)
            for qat in (False,True):
                for activation,factor in ((1,False), *(([(2,True)] if arch==2 else []))):
                    net=BTNet(32,3,qat=qat,arch=arch,scheme=scheme,
                        activation=activation,factorize=factor).to(device)
                    x=loss_of(net,a,.25);x.backward()
                    grads=[p.grad.clone() for p in net.parameters()]
                    net.zero_grad(set_to_none=True)
                    y=loss_of(net,d,.25);y.backward()
                    self.assertTrue(torch.equal(x,y))
                    for p,g in zip(net.parameters(),grads):self.assertTrue(torch.equal(p.grad,g))
    def test_cpu(self):self.run_parity("cpu")
    def test_cuda(self):
        if os.environ.get("BT_OWNER_APPROVED_GPU")!="1" or not torch.cuda.is_available():
            self.skipTest("owner approval and CUDA required")
        self.run_parity("cuda")
if __name__=="__main__":unittest.main()
