"""Parity test: factorised net == folded plain net (float and QAT paths), and zero virtual rows == plain net. Run: python test_virtual_features.py"""
import torch
from nnue_train import BTNet, NUM_FEATURES_KB
from n7_fold_virtual import fold
H = 64; torch.manual_seed(5)
for arch in (2, 3):
    v = BTNet(H, 3, qat=False, arch=arch, scheme=1, virtual=True)
    with torch.no_grad():
        v.vft.copy_(torch.randn_like(v.vft) * 0.03); v.ft.weight[:NUM_FEATURES_KB].mul_(0.5); v.b0.copy_(torch.randn(H) * 0.05)
    plain = BTNet(H, 3, qat=False, arch=arch, scheme=1)
    plain.load_state_dict(fold({"model": v.state_dict(), "config": {}})["model"], strict=True)
    B, K = 512, 24
    f1 = torch.randint(0, NUM_FEATURES_KB, (B, K)); f2 = torch.randint(0, NUM_FEATURES_KB, (B, K))
    f1[:, 16:] = v.pad; f2[:, 20:] = v.pad; bucket = torch.randint(0, 8, (B,))
    for qat in (False, True):
        a = v(f1, f2, bucket, qat=qat); b = plain(f1, f2, bucket, qat=qat)
        d = (a - b).abs().max().item(); print(f"arch {arch} qat {qat}: max |factorised - folded| = {d:.3e}"); assert d < 1e-5
    z = BTNet(H, 3, qat=False, arch=arch, scheme=1, virtual=True); z.load_state_dict({**plain.state_dict(), "vft": torch.zeros(768, H)}, strict=True)
    assert (z(f1, f2, bucket, qat=False) - plain(f1, f2, bucket, qat=False)).abs().max() == 0
# F6: clip_ must bound the folded sum without changing rows that are already inside the range
from nnue_train import CLIP
v = BTNet(H, 3, qat=False, arch=3, scheme=1, virtual=True)
with torch.no_grad():
    v.vft.fill_(1.5); v.ft.weight[:NUM_FEATURES_KB].fill_(1.5); v.ft.weight[0].fill_(-3.0); v.ft.weight[1].fill_(0.25); v.ft.weight[768].fill_(-2.5)
    before = v.ft_weight()[:NUM_FEATURES_KB].clone(); v.clip_(); after = v.ft_weight()[:NUM_FEATURES_KB]
assert after.abs().max() <= CLIP + 1e-5
assert (after - before.clamp(-CLIP, CLIP)).abs().max() < 1e-5
fold({"model": v.state_dict(), "config": {}})
with torch.no_grad():
    v.ft.weight[5].fill_(1.9)
try:
    fold({"model": v.state_dict(), "config": {}}); raise AssertionError("fold accepted out-of-range weights")
except ValueError:
    pass
print("PASS")
