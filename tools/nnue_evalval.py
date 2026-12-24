#!/usr/bin/env python3
"""Evaluate trainer checkpoints on the frozen validation split with a FIXED target, so runs trained with different
--wdl-lambda become comparable (the trainer's own val_loss uses the run's lambda, i.e. a different objective per run).

Reports for every run directory: val_score_mse (target = sigmoid(score/400), lambda 0; the selection metric of
docs/V0.5/N1-PLAN.md amendment 3) and val_result_mse (target = game result, lambda 1; reported only). Read-only."""
import argparse
import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nnue_train as nt  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack", required=True, type=Path)
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, help="write the table as JSON")
    ap.add_argument("--checkpoint", default="checkpoint.pt", help="file inside every run directory (best.pt = lowest validation loss)")
    a = ap.parse_args()
    torch.set_num_threads(4)
    val = torch.from_numpy(nt.load_split(a.pack, "validation"))
    table = []
    for run in a.runs:
        cfg = json.loads((run / "config.json").read_text())
        state = torch.load(run / a.checkpoint, map_location="cpu", weights_only=True)
        net = nt.BTNet(cfg["hidden"], cfg["seed"], residual=cfg.get("residual", False))
        net.load_state_dict(state["model"])
        net.eval()
        row = {"run": run.name, "lr": cfg["lr"], "lambda": cfg["lambda"], "epochs": cfg["epochs"], "step": state["step"], "checkpoint": a.checkpoint, "qat": cfg.get("qat", False),
               "train_shard_limit": cfg["train_shard_limit"],
               "val_score_mse": nt.evaluate_split(net, val, 0.0, torch.device("cpu")),
               "val_result_mse": nt.evaluate_split(net, val, 1.0, torch.device("cpu"))}
        table.append(row)
        print(f"{row['run']:<28} lr {row['lr']:<6} lambda {row['lambda']:<5} epochs {row['epochs']:<3} "
              f"val_score_mse {row['val_score_mse']:.6f}  val_result_mse {row['val_result_mse']:.6f}")
    if a.out:
        a.out.write_text(json.dumps(table, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
