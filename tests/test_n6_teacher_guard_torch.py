"""Host-side actual PyTorch tests. Skipped if PyTorch is not installed."""
import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
try:
    import torch
except ImportError:
    torch=None

@unittest.skipIf(torch is None,'PyTorch unavailable; run on training host')
class TorchGuardTests(unittest.TestCase):
    def test_score_only_target_and_mixed_reversal(self):
        from nnue_train import targets
        d={"score":torch.tensor([150.,-150.,150.]),"wdl":torch.tensor([0,2,255])}
        pure=targets(d,0.)
        mixed=targets(d,.25)
        self.assertTrue(torch.equal(pure,torch.sigmoid(d["score"]/400)))
        self.assertGreater(pure[0].item(),.5)
        self.assertLess(pure[1].item(),.5)
        self.assertLess(mixed[0].item(),.5)
        self.assertGreater(mixed[1].item(),.5)
        self.assertEqual(mixed[2].item(),pure[2].item())

    def test_decay_mask_restore_and_anchor(self):
        from nnue_train import BTNet,FrozenTeacherPrefix,teacher_anchored_loss
        net=BTNet(32,6,qat=True,arch=2,scheme=1)
        pinned={k:v.detach().clone() for k,v in net.state_dict().items()}
        frozen=FrozenTeacherPrefix(net,16,pinned)
        optimizer=torch.optim.AdamW(net.parameters(),lr=0.01,weight_decay=0.1)
        d={"f_stm":torch.tensor([[0,40,200,6144],[101,303,250,6144]]),
           "f_nstm":torch.tensor([[100,300,42,6144],[20,33,20,6144]]),
           "bucket":torch.tensor([0,5]),"score":torch.tensor([120.,-180.]),"wdl":torch.tensor([255,255])}
        _,before=net(d["f_stm"],d["f_nstm"],d["bucket"],teacher_width=16)
        for _ in range(3):
            optimizer.zero_grad(set_to_none=True)
            loss=teacher_anchored_loss(net,d,.25,16,.25)
            loss.backward()
            frozen.mask_grads()
            optimizer.step()
            net.clip_()
            frozen.restore()
            frozen.verify()
        _,after=net(d["f_stm"],d["f_nstm"],d["bucket"],teacher_width=16)
        self.assertTrue(torch.equal(before,after))
        self.assertFalse(torch.equal(net.ft.weight[:,16:],pinned["ft.weight"][:,16:]))
        self.assertFalse(torch.equal(net.w1[:,16:32],pinned["w1"][:,16:32]))
        self.assertFalse(torch.equal(net.w1[:,48:64],pinned["w1"][:,48:64]))
        with torch.no_grad():net.b0[0]+=1
        with self.assertRaises(RuntimeError):FrozenTeacherPrefix(net,16,pinned)

if __name__=="__main__":unittest.main()
