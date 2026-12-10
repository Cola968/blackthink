"""Run CPU identity checks and optional owner-approved CUDA parity test."""
import unittest
import sys
import os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
try:
    import torch
    from nnue_train import epoch_order
except ModuleNotFoundError:
    torch=None

@unittest.skipIf(torch is None,"PyTorch unavailable")
class TestEpochOrder(unittest.TestCase):
    def test_exact_legacy_permutation(self):
        for epoch in (0,1,7):
            g=torch.Generator().manual_seed(123*1000003+epoch)
            old=torch.randperm(10003,generator=g)
            new=epoch_order(10003,123,epoch)
            self.assertTrue(torch.equal(old,new))
            self.assertTrue(torch.equal(old[1024:2048],new[1024:2048]))

    def test_owner_cuda_copy(self):
        if os.environ.get("BT_OWNER_APPROVED_GPU")!="1" or not torch.cuda.is_available():
            self.skipTest("owner CUDA approval and device required")
        expected=epoch_order(10003,123,7)
        actual=epoch_order(10003,123,7,torch.device("cuda"))
        self.assertTrue(torch.equal(expected,actual.cpu()))

if __name__=="__main__":unittest.main()
