"""Run after applying frozen-teacher.patch to the active-warmstart branch.
Requires torch and that branch's normal trainer dependencies.
Example: PYTHONPATH=tools python path/to/test_frozen_teacher_prefix.py
"""
import unittest
import torch
from nnue_train import BTNet, FrozenTeacherPrefix

class FrozenPrefixTest(unittest.TestCase):
    def test_decay_and_clipping_cannot_change_prefix(self):
        net=BTNet(32, 6, qat=True, arch=2, scheme=1)
        pinned={k:v.detach().clone() for k,v in net.state_dict().items()}
        frozen=FrozenTeacherPrefix(net,16,pinned)
        optimizer=torch.optim.AdamW(net.parameters(),lr=0.01,weight_decay=0.1)
        for _ in range(3):
            optimizer.zero_grad(set_to_none=True)
            loss=sum(p.sum() for p in net.parameters())
            loss.backward()
            frozen.mask_grads()
            optimizer.step()
            net.clip_()
            frozen.restore()
            frozen.verify()
        self.assertFalse(torch.equal(net.ft.weight[:,16:],pinned["ft.weight"][:,16:]))
        self.assertFalse(torch.equal(net.w1[:,16:32],pinned["w1"][:,16:32]))
        self.assertFalse(torch.equal(net.w1[:,48:64],pinned["w1"][:,48:64]))
        with torch.no_grad():net.b0[0]+=1
        with self.assertRaises(RuntimeError):FrozenTeacherPrefix(net,16,pinned)

if __name__=="__main__":unittest.main()
