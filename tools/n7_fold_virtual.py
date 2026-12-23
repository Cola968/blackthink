#!/usr/bin/env python3
"""Fold the training-only virtual feature rows of a --virtual-features checkpoint into the real rows: ft.weight[b*768+f] += vft[f]; writes a plain BT-A2/A3 checkpoint
(no 'vft', config without virtual_features/ema) that the unchanged exporter/engine accept. Usage: n7_fold_virtual.py IN.pt OUT.pt"""
import sys, torch
from nnue_train import CLIP, KING_BUCKETS, NUM_FEATURES_KB
def fold(state):
    m = dict(state["model"]); v = m.pop("vft"); w = m["ft.weight"].clone(); nf = NUM_FEATURES_KB
    w[:nf] += v.repeat(KING_BUCKETS, 1); m["ft.weight"] = w
    over = int((w.abs() > CLIP + 1e-4).sum())   # F6: checkpoints trained before the fix can exceed the export bound
    if over: raise ValueError(f"{over} folded feature weights exceed +-{CLIP} (max {float(w.abs().max()):.3f}); not folding - clamping would change the trained network")
    cfg = {k: x for k, x in state.get("config", {}).items() if k not in ("virtual_features", "ema")}
    return {**{k: x for k, x in state.items() if k not in ("model", "config", "optimizer", "ema")}, "model": m, "config": cfg}
if __name__ == "__main__":
    st = torch.load(sys.argv[1], map_location="cpu", weights_only=True)
    if "vft" not in st["model"]: raise SystemExit("no vft in checkpoint: nothing to fold")
    torch.save(fold(st), sys.argv[2]); print("folded ->", sys.argv[2])
