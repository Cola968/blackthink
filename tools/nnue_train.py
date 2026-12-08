#!/usr/bin/env python3
"""Own PyTorch trainer for the Blackthink BT-A1 network (docs/V0.5/CONTRACT.md).

Reads BTDATA packs made by tools/nnue_pack.py, trains (768 -> H)x2 -> 1 with SCReLU and 8 output buckets, validates on the
frozen validation split only, writes resumable checkpoints and metrics.  Deterministic given (pack manifest, seed, config):
the data order of every epoch is a function of (seed, epoch) and the learning-rate schedule a function of the global step, so a
resumed run continues bit-identically on the same device type (tests/test_nnue_train.py checks this on the CPU).

GPU use needs the owner's explicit go-ahead (AGENTS.md): --device cuda is refused unless --owner-approved-gpu is given.
No third-party weights are ever loaded; a fresh run starts from a seeded random initialisation.
"""
import argparse
import hashlib
import json
import math
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import torch

NUM_FEATURES, PAD = 768, 768
BUCKETS = 8
QA, QB, SCALE = 255, 64, 400
CLIP = 1.98          # weights are kept in [-CLIP, CLIP]: |W0q|,|b0q| <= 505 and |W1q| <= 127 (CONTRACT.md section 1 / 2)
WDL_UNKNOWN = 255


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------ data
def load_split(pack_dir, split):
    """All records of one split as a uint8 array (N, 32); shard order from the manifest (reproducible)."""
    pack_dir = Path(pack_dir)
    manifest = json.loads((pack_dir / "manifest.json").read_text())
    if manifest.get("format") != "BTDATA1" or manifest.get("record_bytes") != 32:
        raise ValueError("not a BTDATA1 pack")
    parts = []
    for f in manifest["files"]:
        if f["split"] != split:
            continue
        p = pack_dir / f["file"]
        if sha256_file(p) != f["sha256"]:
            raise ValueError(f"shard checksum mismatch: {f['file']}")
        a = np.fromfile(p, dtype=np.uint8)
        if a.size != 32 * f["rows"]:
            raise ValueError(f"shard size mismatch: {f['file']}")
        parts.append(a.reshape(-1, 32))
    if not parts:
        raise ValueError(f"pack has no '{split}' shards")
    return np.concatenate(parts, axis=0)


def decode(rec):
    """rec: uint8 tensor (B, 32) -> dict of tensors. Pure torch, runs on any device.
    Feature indices follow CONTRACT.md section 1; padding slots hold PAD (=768, a zero row)."""
    B = rec.shape[0]
    dev = rec.device
    r = rec.long()
    bits = ((r[:, :8].unsqueeze(-1) >> torch.arange(8, device=dev)) & 1).reshape(B, 64)  # occupancy, a1 = bit 0
    nib = torch.stack([r[:, 8:24] & 15, r[:, 8:24] >> 4], dim=-1).reshape(B, 32)
    idx = (torch.cumsum(bits, 1) - 1).clamp(min=0)
    code = torch.gather(nib, 1, idx)
    valid = bits == 1
    color = code // 6
    typ = code % 6
    sq = torch.arange(64, device=dev).unsqueeze(0)
    stm = r[:, 27]
    score = r[:, 24] | (r[:, 25] << 8)
    score = torch.where(score >= 32768, score - 65536, score)

    def feats(persp):  # persp: (B,) 0 white / 1 black
        rel = (color != persp.unsqueeze(1)).long()
        osq = sq ^ (56 * persp.unsqueeze(1))
        return torch.where(valid, rel * 384 + typ * 64 + osq, torch.full_like(code, PAD))

    return {"f_stm": feats(stm), "f_nstm": feats(1 - stm), "bucket": ((bits.sum(1) - 2) // 4).clamp(0, BUCKETS - 1),
            "score": score.float(), "wdl": r[:, 26], "pieces": bits.sum(1)}


# ------------------------------------------------------------------ model
class BTNet(torch.nn.Module):
    def __init__(self, hidden, seed, qat=False):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.hidden = hidden
        self.qat = qat
        w0 = torch.randn(NUM_FEATURES + 1, hidden, generator=g) * 0.08
        w0[PAD] = 0
        self.ft = torch.nn.EmbeddingBag(NUM_FEATURES + 1, hidden, mode="sum", padding_idx=PAD, _weight=w0)
        self.b0 = torch.nn.Parameter(torch.zeros(hidden))
        self.w1 = torch.nn.Parameter(torch.randn(BUCKETS, 2 * hidden, generator=g) * (0.5 / math.sqrt(hidden)))
        self.b1 = torch.nn.Parameter(torch.zeros(BUCKETS))

    def forward(self, f_stm, f_nstm, bucket):
        if self.qat:
            # Straight-through fake quantisation mirrors nnue_export.quantise and the
            # integer evaluator's QA/QB grids while retaining float gradients.
            def fake_quant(x, scale):
                rounded = torch.round(x * scale) / scale
                return x + (rounded - x).detach()

            w0 = fake_quant(self.ft.weight, QA)
            bias0 = fake_quant(self.b0, QA)
            w1 = fake_quant(self.w1, QB)
            bias1 = fake_quant(self.b1, QA * QA * QB)
            a0 = torch.nn.functional.embedding_bag(f_stm, w0, None, mode="sum", padding_idx=PAD)
            b0 = torch.nn.functional.embedding_bag(f_nstm, w0, None, mode="sum", padding_idx=PAD)
            a = torch.clamp(a0 + bias0, 0, 1) ** 2
            b = torch.clamp(b0 + bias0, 0, 1) ** 2
            return (torch.cat([a, b], dim=1) * w1[bucket]).sum(1) + bias1[bucket]
        a = torch.clamp(self.ft(f_stm) + self.b0, 0, 1) ** 2
        b = torch.clamp(self.ft(f_nstm) + self.b0, 0, 1) ** 2
        h = torch.cat([a, b], dim=1)
        return (h * self.w1[bucket]).sum(1) + self.b1[bucket]  # "out"; centipawns = out * SCALE

    @torch.no_grad()
    def clip_(self):
        self.ft.weight.clamp_(-CLIP, CLIP)
        self.ft.weight[PAD].zero_()
        self.b0.clamp_(-CLIP, CLIP)
        self.w1.clamp_(-CLIP, CLIP)


def targets(d, lam):
    soft = torch.sigmoid(d["score"] / SCALE)
    known = d["wdl"] != WDL_UNKNOWN
    wdl = d["wdl"].float() / 2.0
    return torch.where(known, lam * wdl + (1 - lam) * soft, soft)


def loss_of(net, d, lam):
    return ((torch.sigmoid(net(d["f_stm"], d["f_nstm"], d["bucket"])) - targets(d, lam)) ** 2).mean()


@torch.no_grad()
def evaluate_split(net, data, lam, device, batch=65536):
    total, n = 0.0, 0
    for s in range(0, data.shape[0], batch):
        d = decode(data[s:s + batch].to(device))
        total += loss_of(net, d, lam).item() * d["bucket"].shape[0]
        n += d["bucket"].shape[0]
    return total / max(n, 1)


# ------------------------------------------------------------------ checkpoints
def atomic_save(obj, path):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix="ckpt-tmp-", suffix=".pt")
    os.close(fd)
    try:
        torch.save(obj, tmp)
        # Windows does not allow _commit/fsync on a read-only file handle.
        # Keep the temporary checkpoint writable until the durability barrier.
        with open(tmp, "r+b") as f:
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def lr_at(step, total, base, final_ratio):
    c = 0.5 * (1 + math.cos(math.pi * min(step, total) / max(total, 1)))
    return base * (final_ratio + (1 - final_ratio) * c)


def train(args):
    if args.device.startswith("cuda") and not args.owner_approved_gpu:
        raise SystemExit("refusing to use the GPU: GPU training needs the owner's explicit go-ahead (AGENTS.md). "
                         "Pass --owner-approved-gpu only after that approval.")
    device = torch.device(args.device)
    if device.type == "cuda":
        # Set before the first CUDA context / cuBLAS handle is created.
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
        torch.backends.cuda.matmul.allow_tf32 = False
    if device.type == "cpu":
        torch.set_num_threads(args.threads)
    torch.use_deterministic_algorithms(True)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pack_manifest = sha256_file(Path(args.pack) / "manifest.json")
    init_checkpoint_sha256 = sha256_file(args.init_checkpoint) if args.init_checkpoint else None
    cfg = {"hidden": args.hidden, "seed": args.seed, "batch": args.batch, "epochs": args.epochs, "lr": args.lr,
           "lr_final_ratio": args.lr_final_ratio, "weight_decay": args.weight_decay, "lambda": args.wdl_lambda,
           "qat": args.qat,
           "init_checkpoint_sha256": init_checkpoint_sha256,
           "pack_manifest_sha256": pack_manifest, "arch": "BT-A1", "device_type": device.type, "torch": str(torch.__version__)}
    cfg_path = out / "config.json"
    if cfg_path.exists():
        if json.loads(cfg_path.read_text()) != cfg:
            raise SystemExit("resume rejected: configuration, pack or torch version differs from this run directory")
    else:
        cfg_path.write_text(json.dumps(cfg, sort_keys=True, indent=1))
    train_data = torch.from_numpy(load_split(args.pack, "train"))
    val_data = torch.from_numpy(load_split(args.pack, "validation"))
    if device.type != "cpu":
        train_data, val_data = train_data.to(device), val_data.to(device)
    n = train_data.shape[0]
    steps_per_epoch = n // args.batch
    if steps_per_epoch < 1:
        raise SystemExit(f"training split ({n} rows) is smaller than one batch ({args.batch})")
    total_steps = steps_per_epoch * args.epochs

    torch.manual_seed(args.seed)
    net = BTNet(args.hidden, args.seed, qat=args.qat).to(device)
    opt = torch.optim.AdamW([net.ft.weight, net.b0, net.w1, net.b1], lr=args.lr, weight_decay=args.weight_decay)
    step = 0
    ck = out / "checkpoint.pt"
    best_ck = out / "best_checkpoint.pt"
    best_val_loss = float("inf")
    if ck.exists():
        state = torch.load(ck, map_location=device, weights_only=True)
        if state.get("config") != cfg:
            raise SystemExit("resume rejected: checkpoint configuration differs from this run")
        net.load_state_dict(state["model"])
        opt.load_state_dict(state["optimizer"])
        step = state["step"]
        best_val_loss = state.get("best_val_loss", float("inf"))
        if best_ck.exists():
            best_state = torch.load(best_ck, map_location="cpu", weights_only=True)
            best_val_loss = min(best_val_loss, best_state.get("best_val_loss", float("inf")))
        print(f"resumed at step {step}/{total_steps}", flush=True)
    elif args.init_checkpoint:
        init_state = torch.load(args.init_checkpoint, map_location=device, weights_only=True)
        init_cfg = init_state.get("config", {})
        if (init_cfg.get("arch") != "BT-A1" or init_cfg.get("hidden") != args.hidden
                or init_cfg.get("qat") != args.qat):
            raise SystemExit("initial checkpoint rejected: arch, hidden size or QAT mode differs")
        if "model" not in init_state or "ft.weight" not in init_state["model"]:
            raise SystemExit("initial checkpoint rejected: missing model weights")
        net.load_state_dict(init_state["model"], strict=True)
        # Deliberately keep the new run's optimizer fresh; only the network weights are transferred.
        print(f"initialized model from checkpoint sha256={init_checkpoint_sha256}", flush=True)
    metrics = out / "metrics.jsonl"

    def log(rec):
        with open(metrics, "a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")

    def save():
        atomic_save({"model": net.state_dict(), "optimizer": opt.state_dict(), "step": step,
                     "best_val_loss": best_val_loss, "config": cfg}, ck)

    t0 = time.time()
    while step < total_steps:
        epoch, k = divmod(step, steps_per_epoch)
        g = torch.Generator().manual_seed(args.seed * 1000003 + epoch)
        perm = torch.randperm(n, generator=g)
        batch_idx = perm[k * args.batch:(k + 1) * args.batch]
        d = decode(train_data[batch_idx.to(train_data.device)].to(device))
        for grp in opt.param_groups:
            grp["lr"] = lr_at(step, total_steps, args.lr, args.lr_final_ratio)
        opt.zero_grad(set_to_none=True)
        loss = loss_of(net, d, args.wdl_lambda)
        loss.backward()
        opt.step()
        net.clip_()
        step += 1
        if step % args.log_every == 0:
            log({"step": step, "epoch": epoch, "train_loss": loss.item(), "lr": opt.param_groups[0]["lr"],
                 "elapsed_s": round(time.time() - t0, 1)})
        if step % steps_per_epoch == 0:
            vl = evaluate_split(net, val_data, args.wdl_lambda, device)
            log({"step": step, "epoch": epoch + 1, "val_loss": vl})
            print(f"epoch {epoch + 1}/{args.epochs}: val_loss {vl:.6f} (step {step}, {time.time() - t0:.0f} s)", flush=True)
            if vl < best_val_loss:
                best_val_loss = vl
                atomic_save({"model": net.state_dict(), "optimizer": opt.state_dict(), "step": step,
                             "best_val_loss": best_val_loss, "config": cfg}, best_ck)
            save()
        elif args.checkpoint_every and step % args.checkpoint_every == 0:
            save()
        if args.stop_after_steps and step >= args.stop_after_steps:
            save()
            print(f"stopped at step {step} on request (resume with the same command)", flush=True)
            return
    save()
    print("training finished", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pack", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path, help="run directory (config.json, checkpoint.pt, metrics.jsonl); rerun to resume")
    p.add_argument("--hidden", type=int, default=128)
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--batch", type=int, default=16384)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--lr-final-ratio", type=float, default=0.01)
    p.add_argument("--weight-decay", type=float, default=0.0)
    p.add_argument("--qat", action="store_true", help="train with the exporter's QA/QB fake-quantisation grids")
    p.add_argument("--init-checkpoint", type=Path, help="warm-start model weights from a compatible checkpoint; optimizer starts fresh")
    p.add_argument("--wdl-lambda", type=float, default=0.25, help="weight of the game result in the target (unknown results use 0)")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--device", default="cpu")
    p.add_argument("--owner-approved-gpu", action="store_true", help="only after the owner's explicit go-ahead")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--log-every", type=int, default=50)
    p.add_argument("--checkpoint-every", type=int, default=0, help="steps between mid-epoch checkpoints (0 = per epoch only)")
    p.add_argument("--stop-after-steps", type=int, default=0, help="testing: stop (with checkpoint) after this global step")
    train(p.parse_args())


if __name__ == "__main__":
    main()

