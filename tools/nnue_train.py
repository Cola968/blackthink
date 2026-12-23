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
from n6_stream_data import MMapSplit, ChunkShuffle
from n6_wdl_policy import resolve_wdl_lambda

NUM_FEATURES, PAD = 768, 768
KING_BUCKETS = 8                                  # BT-A2 (docs/V0.5/N4-ARCH.md): 8 king buckets x 768 features
NUM_FEATURES_KB, PAD_KB = NUM_FEATURES * KING_BUCKETS, NUM_FEATURES * KING_BUCKETS
_NPM = [0, 3, 3, 5, 9, 0]                        # non-pawn material values for output-bucket scheme 1
BUCKETS = 8
QA, QB, SCALE = 255, 64, 400
CLIP = 1.98          # weights are kept in [-CLIP, CLIP]: |W0q|,|b0q| <= 505 and |W1q| <= 127 (CONTRACT.md section 1 / 2)
WDL_UNKNOWN = 255

# ---- the engine's classical evaluation (src/eval.cpp), integer-exact, for the residual / hybrid experiment H ----
# (docs/V0.5/STRENGTH-PLAN.md section 4). tests/test_nnue_train.py compares this port with the engine's `eval` output.
_MG = [100, 310, 330, 480, 950, 0]
_EG = [120, 290, 320, 520, 980, 0]
_PH = [0, 1, 1, 2, 4, 0]


def _classical_tables():
    mg = [[0] * 64 for _ in range(6)]
    eg = [[0] * 64 for _ in range(6)]
    for sq in range(64):
        f, r = sq % 8, sq // 8
        cf, cr = max(3 - f, f - 4), max(3 - r, r - 4)
        centre, rim = cf + cr, max(cf, cr)
        if r in (0, 7):
            mg[0][sq] = 0
        elif f in (3, 4):
            mg[0][sq] = -10 if r == 1 else (r - 1) * 8
        else:
            mg[0][sq] = (r - 1) * 3
        eg[0][sq] = 0 if r in (0, 7) else (r - 1) * 12
        mg[1][sq] = 20 - 8 * centre - (10 if rim == 3 else 0)
        eg[1][sq] = 15 - 6 * centre
        mg[2][sq] = 10 - 4 * centre - (5 if rim == 3 else 0)
        eg[2][sq] = 8 - 3 * centre
        mg[3][sq] = (20 if r == 6 else 0) + (5 if f in (3, 4) else 0)
        eg[3][sq] = 15 if r == 6 else 0
        mg[4][sq] = 5 - 2 * centre
        eg[4][sq] = 10 - 4 * centre
        mg[5][sq] = -25 * r + (15 if f <= 2 or f >= 6 else -10) - (20 if r >= 2 else 0)
        eg[5][sq] = 20 - 10 * centre
    return mg, eg


_CLASSICAL_CACHE = {}


def classical_cp(color, typ, valid, sq, stm):
    """Side-to-move classical evaluation in cp (torch int64 -> float), identical to bt::evaluate (tapered material + PST, bishop pair).
    color/typ/valid/sq: (B, 64); stm: (B,)."""
    dev = color.device
    if dev not in _CLASSICAL_CACHE:
        mg, eg = _classical_tables()
        _CLASSICAL_CACHE[dev] = (
            torch.tensor([[_MG[t] + mg[t][s] for s in range(64)] for t in range(6)], device=dev),  # [type][square seen from white]
            torch.tensor([[_EG[t] + eg[t][s] for s in range(64)] for t in range(6)], device=dev), torch.tensor(_PH, device=dev))
    mgv, egv, ph = _CLASSICAL_CACHE[dev]
    s = torch.where(color == 0, sq, sq ^ 56)  # mirror for Black
    v = valid.long()
    sign = (1 - 2 * color) * v  # +1 white, -1 black piece
    mgs = (sign * mgv[typ, s]).sum(1)
    egs = (sign * egv[typ, s]).sum(1)
    phase = torch.clamp((ph[typ] * v).sum(1), max=24)
    for c in (0, 1):  # bishop pair: +30 mg / +40 eg
        pair = (((color == c) & (typ == 2)).long() * v).sum(1) >= 2
        sg = 1 if c == 0 else -1
        mgs = mgs + sg * 30 * pair.long()
        egs = egs + sg * 40 * pair.long()
    num = mgs * phase + egs * (24 - phase)
    score = torch.div(num, 24, rounding_mode="trunc")  # C++ integer division truncates toward zero
    return torch.where(stm == 0, score, -score).float()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------ data
def load_split(pack_dir, split, max_shards=0):
    """All records of one split as a uint8 array (N, 32); shard order from the manifest (reproducible).
    max_shards > 0 keeps only the first K shard files of the split (a hash-defined subset of positions, used for learning curves)."""
    pack_dir = Path(pack_dir)
    manifest = json.loads((pack_dir / "manifest.json").read_text())
    if manifest.get("format") != "BTDATA1" or manifest.get("record_bytes") != 32:
        raise ValueError("not a BTDATA1 pack")
    parts = []
    for f in [f for f in manifest["files"] if f["split"] == split][:max_shards or None]:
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


def check_side_to_move(pack_dir, allow_single_colour=False, blocks=64, block=4096):
    """Refuse a pack whose train or validation rows are (nearly) all one side to move (N1 bug: even sampling step).
    Reads evenly spaced blocks only; packs under 1000 rows are not judged. Full audit: tools/data_audit.py."""
    manifest = json.loads((Path(pack_dir) / "manifest.json").read_text())
    for split in ("train", "validation"):
        parts = [np.memmap(Path(pack_dir) / f["file"], np.uint8, "r").reshape(-1, 32) for f in manifest["files"] if f["split"] == split and f["rows"]]
        rows = sum(map(len, parts))
        if rows < 1000:
            continue
        seen = black = 0
        for a in parts:
            want = max(1, blocks * len(a) // rows)
            for start in np.linspace(0, max(0, len(a) - block), want).astype(np.int64):
                column = np.asarray(a[start:start + block, 27])
                seen += len(column); black += int(column.sum())
        share = black / seen
        if not 0.4 <= share <= 0.6:
            text = f"{split}: black-to-move share {share:.3f} (expected 0.4..0.6)"
            if not allow_single_colour:
                raise ValueError(text + "; audit the pack with tools/data_audit.py, or pass --allow-single-colour for a deliberate experiment")
            print("WARNING " + text, flush=True)


def decode(rec, arch=1, scheme=0, *, need_classical=True):
    """rec: uint8 tensor (B, 32) -> dict of tensors. Pure torch, runs on any device.
    Feature indices follow CONTRACT.md section 1; padding slots hold PAD (=768, a zero row). arch 2 (BT-A2): king-bucketed features
    (pad = 6144) and, with scheme 1, output buckets by non-pawn material (src/nnue.cpp is the reference)."""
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
        if arch == 1:
            return torch.where(valid, rel * 384 + typ * 64 + osq, torch.full_like(code, PAD))
        own_king = valid & (typ == 5) & (color == persp.unsqueeze(1))
        ksq = (own_king.long() * sq).sum(1)                       # exactly one own king in every legal position
        ko = ksq ^ (56 * persp)
        if arch == 3:                                             # BT-A3 (N7-A, feature set 3): horizontal king mirroring; src/nnue.cpp king_state() is the reference
            mir = (ko & 7) >= 4
            fl = torch.where(mir, 7 - (ko & 7), ko & 7)
            bucket = ((ko >> 3) >> 1) * 2 + (fl >> 1)             # 4 rank pairs x 2 file pairs (a-b | c-d) of the mirrored king
            osq = osq ^ (7 * mir.long()).unsqueeze(1)
        else:
            bucket = ((ko >> 3) >> 1) * 2 + ((ko & 7) >> 2)       # 4 rank pairs x 2 board halves; no mirroring (exact A1 widening)
        f = bucket.unsqueeze(1) * 768 + rel * 384 + typ * 64 + osq
        return torch.where(valid, f, torch.full_like(code, PAD_KB))

    if scheme == 1:
        npm = (torch.tensor(_NPM, device=dev)[typ] * valid.long()).sum(1)
        out_bucket = (npm // 8).clamp(0, BUCKETS - 1)
    else:
        out_bucket = ((bits.sum(1) - 2) // 4).clamp(0, BUCKETS - 1)
    d = {"f_stm": feats(stm), "f_nstm": feats(1 - stm), "bucket": out_bucket,
            "score": score.float(), "wdl": r[:, 26], "pieces": bits.sum(1)}
    if need_classical:
        d["classical"] = classical_cp(color, typ, valid, sq.expand(B, 64), stm)
    return d


# ------------------------------------------------------------------ model
class BTNet(torch.nn.Module):
    def __init__(self, hidden, seed, qat=False, residual=False, arch=1, scheme=0, virtual=False):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.hidden = hidden
        self.arch, self.scheme = arch, scheme
        nf = NUM_FEATURES_KB if arch in (2, 3) else NUM_FEATURES
        self.nf = self.pad = nf
        self.qat = qat
        self.residual = residual  # prediction = classical evaluation + net (experiment H); the exported net is only the residual
        w0 = torch.randn(nf + 1, hidden, generator=g) * 0.08
        w0[nf] = 0
        self.ft = torch.nn.EmbeddingBag(nf + 1, hidden, mode="sum", padding_idx=nf, _weight=w0)
        self.b0 = torch.nn.Parameter(torch.zeros(hidden))
        self.w1 = torch.nn.Parameter(torch.randn(BUCKETS, 2 * hidden, generator=g) * (0.5 / math.sqrt(hidden)))
        self.b1 = torch.nn.Parameter(torch.zeros(BUCKETS))
        self.virtual = bool(virtual)
        if self.virtual:
            if arch not in (2, 3): raise ValueError("virtual (factorised) features need a king-bucket arch (2 or 3)")
            # training-only shared rows: effective row (bucket b, feature f) = ft[b*768+f] + vft[f]; folded into ft at export (tools/n7_fold_virtual.py), so the engine/format never change
            self.vft = torch.nn.Parameter(torch.zeros(NUM_FEATURES, hidden))

    def ft_weight(self):
        """Effective feature-transformer weight (folded view). Without virtual features this is exactly ft.weight."""
        if not self.virtual: return self.ft.weight
        return torch.cat([self.ft.weight[:self.nf] + self.vft.repeat(KING_BUCKETS, 1), self.ft.weight[self.nf:]], dim=0)

    def grid_params(self):
        """(ft.weight, b0, w1, b1) on the export grids with straight-through gradients. The rounding decision is taken in float64
        exactly like nnue_export.quantise (numpy rint on float64(weight) * scale, ties to even), so the grid used in training is the
        grid that is exported."""
        def fake_quant(x, scale):
            k = torch.round(x.detach().double() * scale)
            return x + (k.to(x.dtype) / scale - x).detach()

        return (fake_quant(self.ft_weight(), QA), fake_quant(self.b0, QA), fake_quant(self.w1, QB),
                fake_quant(self.b1, QA * QA * QB))

    def forward(self, f_stm, f_nstm, bucket, qat=None, grid=None, teacher_width=0):
        """qat=None: the net's own mode; True: weights on the export grids (what the integer engine computes, up to the final
        truncation); False: plain float weights."""
        if self.qat if qat is None else qat:
            w0, bias0, w1, bias1 = self.grid_params() if grid is None else grid
            a0 = torch.nn.functional.embedding_bag(f_stm, w0, None, mode="sum", padding_idx=self.pad)
            b0 = torch.nn.functional.embedding_bag(f_nstm, w0, None, mode="sum", padding_idx=self.pad)
            a = torch.clamp(a0 + bias0, 0, 1) ** 2
            b = torch.clamp(b0 + bias0, 0, 1) ** 2
            weights = w1[bucket]
            out = (torch.cat([a, b], dim=1) * weights).sum(1) + bias1[bucket]
            if teacher_width:
                # The prefix is fixed. Detach the anchor: only the added channels learn.
                h, H = teacher_width, self.hidden
                teacher = ((a[:, :h] * weights[:, :h]).sum(1) +
                           (b[:, :h] * weights[:, H:H+h]).sum(1) + bias1[bucket])
                return out, teacher.detach()
            return out
        if teacher_width:
            raise ValueError("teacher anchor requires QAT")
        if self.virtual:
            fw = self.ft_weight()
            a = torch.clamp(torch.nn.functional.embedding_bag(f_stm, fw, None, mode="sum", padding_idx=self.pad) + self.b0, 0, 1) ** 2
            b = torch.clamp(torch.nn.functional.embedding_bag(f_nstm, fw, None, mode="sum", padding_idx=self.pad) + self.b0, 0, 1) ** 2
        else:
            a = torch.clamp(self.ft(f_stm) + self.b0, 0, 1) ** 2
            b = torch.clamp(self.ft(f_nstm) + self.b0, 0, 1) ** 2
        h = torch.cat([a, b], dim=1)
        return (h * self.w1[bucket]).sum(1) + self.b1[bucket]  # "out"; centipawns = out * SCALE

    @torch.no_grad()
    def clip_(self):
        if self.virtual:
            # F6: the exported row is ft + vft, so the limit applies to the SUM (the loader's accumulator bound assumes |w| <= CLIP).
            # ft alone may leave the range when vft has the opposite sign; clamping it first would change the network.
            self.vft.clamp_(-CLIP, CLIP)
            shared = self.vft.repeat(KING_BUCKETS, 1)
            body = self.ft.weight[:self.nf]
            total = body + shared
            body.copy_(torch.where(total.abs() > CLIP, total.clamp(-CLIP, CLIP) - shared, body))
        else:
            self.ft.weight.clamp_(-CLIP, CLIP)
        self.ft.weight[self.pad].zero_()
        self.b0.clamp_(-CLIP, CLIP)
        self.w1.clamp_(-CLIP, CLIP)


class FrozenTeacherPrefix:
    """Keep the original deployed teacher subnetwork immutable during training.

    Zero its gradients, then restore exact initialized values after AdamW and
    clipping. This also protects against decoupled weight decay. On resume,
    reject a changed frozen prefix rather than silently accepting drift.
    """
    def __init__(self, net, width, initial_state):
        if not (0 < width < net.hidden and width % 16 == 0):
            raise ValueError("invalid frozen teacher width")
        h = net.hidden
        self.slices = [
            (net.ft.weight, (slice(None), slice(0, width)), initial_state["ft.weight"]),
            (net.b0, slice(0, width), initial_state["b0"]),
            (net.w1, (slice(None), slice(0, width)), initial_state["w1"]),
            (net.w1, (slice(None), slice(h, h + width)), initial_state["w1"]),
            (net.b1, slice(None), initial_state["b1"]),
        ]
        self.slices = [(param, index, initial[index].detach().to(param.device).clone())
                       for param, index, initial in self.slices]
        self.verify()

    @torch.no_grad()
    def verify(self):
        for param, index, initial in self.slices:
            if not torch.equal(param[index], initial):
                raise RuntimeError("frozen teacher prefix drift")

    @torch.no_grad()
    def mask_grads(self):
        for param, index, _ in self.slices:
            if param.grad is not None:
                param.grad[index].zero_()

    @torch.no_grad()
    def restore(self):
        for param, index, initial in self.slices:
            param[index].copy_(initial)


def widen_to_kb(state):
    """BT-A1 weights -> BT-A2 weights computing exactly the same function: every king bucket starts as a copy of the 768 A1 rows
    (the pad row stays zero). Output weights and biases are unchanged (output-bucket scheme 0 is the same piece-count rule)."""
    w = state["ft.weight"]
    out = dict(state)
    out["ft.weight"] = torch.cat([w[:NUM_FEATURES].repeat(KING_BUCKETS, 1), w[NUM_FEATURES:]], dim=0)
    return out


def mirror_init_from_a2(state):
    """BT-A2 weights -> BT-A3 (N7-A) warm start. A3 bucket (rank pair r, file pair g in {a-b, c-d}) always sees the king mirrored to files a-d and all
    squares mirrored with it. A2 knew two separate buckets per rank pair: left half (king on a-d, squares as is) and right half (king on e-h).
    Start every A3 row as the mean of the A2 left-half row and the mirrored A2 right-half row (square index ^ 7), for both file pairs g.
    This is NOT function preserving (the A2 left/right functions differ), it only gives a sane start; control runs use the same init and data."""
    w = state["ft.weight"]; out = dict(state); nf = NUM_FEATURES_KB; pad = w[nf:]; body = w[:nf].reshape(KING_BUCKETS, 768, -1).clone(); new = torch.zeros_like(body)
    idx = torch.arange(768); sq = idx % 64; mir = idx - sq + (sq ^ 7)
    for r in range(4):
        left, right = body[r * 2 + 0], body[r * 2 + 1]
        mean = 0.5 * (left + right[mir])
        new[r * 2 + 0] = mean; new[r * 2 + 1] = mean
    out["ft.weight"] = torch.cat([new.reshape(nf, -1), pad], dim=0)
    return out


def targets(d, lam):
    soft = torch.sigmoid(d["score"] / SCALE)
    if lam == 0.0:
        return soft
    known = d["wdl"] != WDL_UNKNOWN
    wdl = d["wdl"].float() / 2.0
    return torch.where(known, lam * wdl + (1 - lam) * soft, soft)


def predict(net, d, grid=None):
    """Network output in 'out' units (cp = out * SCALE); for a residual net the classical evaluation is added."""
    out = net(d["f_stm"], d["f_nstm"], d["bucket"], grid=grid) if grid is not None else net(d["f_stm"], d["f_nstm"], d["bucket"])
    return out + d["classical"] / SCALE if getattr(net, "residual", False) else out


def loss_of(net, d, lam, grid=None):
    return ((torch.sigmoid(predict(net, d, grid)) - targets(d, lam)) ** 2).mean()


@torch.no_grad()
def evaluate_split(net, data, lam, device, batch=65536):
    total, n = 0.0, 0
    # No optimizer update during validation: the exact same QAT grid is reusable.
    grid = net.grid_params() if getattr(net, "qat", False) else None
    for s in range(0, data.shape[0], batch):
        rec = torch.from_numpy(data.read(s,min(s+batch,data.shape[0]))) if isinstance(data,MMapSplit) else data[s:s+batch]
        d = decode(rec.to(device), getattr(net, "arch", 1), getattr(net, "scheme", 0), need_classical=getattr(net, "residual", False))
        total += loss_of(net, d, lam, grid).item() * d["bucket"].shape[0]
        n += d["bucket"].shape[0]
    return total / max(n, 1)


def teacher_anchored_loss(net, d, lam, width, anchor):
    out, teacher = net(d["f_stm"], d["f_nstm"], d["bucket"], teacher_width=width)
    prob = torch.sigmoid(out)
    # Anchor guards against learning noise. This is not a chess-strength metric.
    fit = ((prob - targets(d, lam)) ** 2).mean()
    drift = ((prob - torch.sigmoid(teacher)) ** 2).mean()
    return fit + anchor * drift


@torch.no_grad()
def evaluate_teacher_guard(net, data, lam, device, width, drift_cp, max_drift_cp, batch=32768):
    """All validation records, not training or dev FEN. Compare to actual frozen teacher function."""
    sums = [0.0, 0.0]
    common = {k: [0.0, 0.0] for k in (0.0, 0.25)}
    n = over = 0
    worst = 0.0
    grid = net.grid_params()
    for s in range(0, data.shape[0], batch):
        rec = torch.from_numpy(data.read(s,min(s+batch,data.shape[0]))) if isinstance(data,MMapSplit) else data[s:s+batch]
        d = decode(rec.to(device), net.arch, net.scheme, need_classical=False)
        out, teacher = net(d["f_stm"], d["f_nstm"], d["bucket"], grid=grid, teacher_width=width)
        if not torch.isfinite(out).all() or not torch.isfinite(teacher).all():
            raise RuntimeError("nonfinite candidate or teacher prediction")
        y = targets(d, lam)
        tp, cp = torch.sigmoid(teacher), torch.sigmoid(out)
        sums[0] += ((tp - y) ** 2).double().sum().item()
        sums[1] += ((cp - y) ** 2).double().sum().item()
        # Fixed comparison targets regardless of which objective this arm optimizes.
        for weight, totals in common.items():
            shared_y = targets(d, weight)
            totals[0] += ((tp - shared_y) ** 2).double().sum().item()
            totals[1] += ((cp - shared_y) ** 2).double().sum().item()
        delta = (out - teacher).abs() * SCALE
        over += int((delta > drift_cp).sum().item())
        worst = max(worst, delta.max().item())
        n += len(y)
    if n == 0:
        raise ValueError("empty validation split")
    a,b = [x/n for x in sums]
    return {"teacher_loss":a, "candidate_loss":b, "fraction_over_drift":over/n,
            "max_abs_drift_cp":worst, "n":n,
            "common_objectives":{str(k):{"teacher_mse":v[0]/n,"candidate_mse":v[1]/n} for k,v in common.items()},
            "pass_guard":bool(b < a and over/n <= .05 and worst <= max_drift_cp)}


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
        if path.name == "checkpoint.pt" and path.exists():
            # keep the previous resume point: if the newest one is damaged, training continues from this one
            try:
                os.replace(path, path.with_name("checkpoint.prev.pt"))
            except PermissionError:
                pass
        for attempt in range(8):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if attempt == 7:
                    raise
                time.sleep(min(0.5, 0.01 * 2**attempt))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def lr_at(step, total, base, final_ratio):
    c = 0.5 * (1 + math.cos(math.pi * min(step, total) / max(total, 1)))
    return base * (final_ratio + (1 - final_ratio) * c)


def lr_scaled(step, total, base, final_ratio, warmup=0):
    """lr_at with an optional linear warmup over the first `warmup` steps; warmup=0 returns exactly lr_at."""
    lr = lr_at(step, total, base, final_ratio)
    if warmup > 0 and step < warmup:
        lr *= (step + 1) / warmup
    return lr


def train(args):
    if args.hidden % 16 or not 16 <= args.hidden <= 1024:
        raise ValueError("hidden size must be a multiple of 16 in 16..1024")
    if args.device.startswith("cuda") and not args.owner_approved_gpu:
        raise SystemExit("refusing to use the GPU: GPU training needs the owner's explicit go-ahead (AGENTS.md). "
                         "Pass --owner-approved-gpu only after that approval.")
    frozen_width = getattr(args, "freeze_teacher_hidden", 0)
    args.wdl_lambda = resolve_wdl_lambda(args.wdl_lambda, bool(frozen_width))
    pinned = None
    teacher_sha = None
    if frozen_width:
        if (not args.init_checkpoint or not args.teacher_bnn or not args.qat or not args.save_best
                or args.residual or not 0 < frozen_width < args.hidden or frozen_width % 16
                or not math.isfinite(args.teacher_anchor) or args.teacher_anchor < 0
                or not 0 < args.teacher_drift_cp <= args.teacher_max_drift_cp < math.inf):
            raise ValueError("frozen teacher requires actual teacher BNN, active QAT init, --save-best, safe policy")
        from n6_teacher_guard import check_float_init
        from n6_widen_nnue import read_bnn
        info = read_bnn(args.teacher_bnn)[1]
        if (info[1], info[4]) != (args.arch, args.bucket_scheme):
            raise ValueError("teacher architecture or output bucket scheme mismatch")
        teacher_sha = sha256_file(args.teacher_bnn)
        pinned = torch.load(args.init_checkpoint, map_location="cpu", weights_only=True)
        if pinned.get("teacher_bnn_sha256") != teacher_sha or not pinned.get("active_pair_weight"):
            raise ValueError("init not bound to the exact teacher BNN")
        h,H = check_float_init(args.teacher_bnn, {k:v.detach().numpy() for k,v in pinned["model"].items()})
        if (h,H) != (frozen_width,args.hidden):
            raise ValueError("frozen teacher width does not match BNN")
        print(f"verified exact active initialization from teacher sha256={teacher_sha}", flush=True)
    elif args.teacher_bnn:
        raise ValueError("--teacher-bnn requires --freeze-teacher-hidden")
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
    check_side_to_move(args.pack, getattr(args, "allow_single_colour", False))
    pack_manifest = sha256_file(Path(args.pack) / "manifest.json")
    init_sha = sha256_file(args.init_checkpoint) if args.init_checkpoint else None
    cfg = {"hidden": args.hidden, "seed": args.seed, "batch": args.batch, "epochs": args.epochs, "lr": args.lr,
           "lr_final_ratio": args.lr_final_ratio, "weight_decay": args.weight_decay, "lambda": args.wdl_lambda,
           "qat": args.qat,
           **({"residual": True} if args.residual else {}),
           **({"bucket_scheme": args.bucket_scheme} if args.arch in (2, 3) else {}),
           **({"init_checkpoint_sha256": init_sha} if init_sha else {}),  # same key as Codex' warm-start trainer (PR #16)
           "pack_manifest_sha256": pack_manifest, "train_shard_limit": args.train_shard_limit, "arch": {1: "BT-A1", 2: "BT-A2", 3: "BT-A3"}[args.arch], "device_type": device.type, "torch": str(torch.__version__)}
    # optional, default-off knobs: keys are added only when used so existing run directories keep an identical config
    if getattr(args, "warmup_steps", 0) > 0:
        cfg["warmup_steps"] = args.warmup_steps
    if getattr(args, "load_init_optimizer", False):
        cfg["load_init_optimizer"] = True
    if getattr(args, "virtual_features", False):
        if args.arch not in (2, 3) or args.residual or args.freeze_teacher_hidden: raise SystemExit("--virtual-features: only plain king-bucket training (arch 2/3, no residual, no frozen teacher prefix)")
        cfg["virtual_features"] = True
    if getattr(args, "ema", 0.0) > 0:
        cfg["ema"] = args.ema
    if frozen_width:
        cfg.update(freeze_teacher_hidden=frozen_width, teacher_bnn_sha256=teacher_sha,
                   teacher_anchor=args.teacher_anchor, teacher_drift_cp=args.teacher_drift_cp,
                   teacher_max_drift_cp=args.teacher_max_drift_cp, teacher_guard_version=1)
    stream_rows = getattr(args, "stream_chunk_rows", 0)
    resident = getattr(args, "resident_chunk_shuffle", False)
    if resident and (not stream_rows or device.type != "cuda"):
        raise ValueError("resident chunk shuffle requires CUDA and --stream-chunk-rows")
    if resident:
        cfg["resident_chunk_shuffle"] = True
    if stream_rows:
        cfg.update({"stream_chunk_rows": stream_rows, "shuffle": "chunk-v1", "numpy": np.__version__})
    cfg_path = out / "config.json"
    if cfg_path.exists():
        if json.loads(cfg_path.read_text()) != cfg:
            raise SystemExit("resume rejected: configuration, pack or torch version differs from this run directory")
    else:
        cfg_path.write_text(json.dumps(cfg, sort_keys=True, indent=1))
    resident_data = None
    if stream_rows:
        train_data = MMapSplit(args.pack, "train", args.train_shard_limit)
        val_data = MMapSplit(args.pack, "validation")
        shuffle = ChunkShuffle(train_data, args.batch, stream_rows, args.seed)
        if resident:
            needed = train_data.shape[0] * 32
            free, _ = torch.cuda.mem_get_info(device)
            if needed > free // 4 or free - needed < 2 * 1024**3:
                raise RuntimeError("resident pack exceeds conservative VRAM budget; use mmap mode")
            resident_data = torch.empty(train_data.shape,dtype=torch.uint8,device=device)
            for s in range(0, train_data.shape[0], stream_rows):
                stop = min(s + stream_rows,train_data.shape[0])
                resident_data[s:stop].copy_(torch.from_numpy(train_data.read(s,stop)))
            print(f"resident training records: {needed} bytes; same chunk-v1 order",flush=True)
    else:
        train_data = torch.from_numpy(load_split(args.pack, "train", args.train_shard_limit))
        val_data = torch.from_numpy(load_split(args.pack, "validation"))
        if device.type != "cpu":
            train_data, val_data = train_data.to(device), val_data.to(device)
    n = train_data.shape[0]
    steps_per_epoch = n // args.batch
    if steps_per_epoch < 1:
        raise SystemExit(f"training split ({n} rows) is smaller than one batch ({args.batch})")
    total_steps = steps_per_epoch * args.epochs

    torch.manual_seed(args.seed)
    if args.arch == 1 and args.bucket_scheme != 0:
        raise SystemExit("bucket scheme 1 needs --arch 2")
    net = BTNet(args.hidden, args.seed, qat=args.qat, residual=args.residual, arch=args.arch, scheme=args.bucket_scheme, virtual=getattr(args, "virtual_features", False)).to(device)
    opt = torch.optim.AdamW([net.ft.weight, net.b0, net.w1, net.b1] + ([net.vft] if net.virtual else []), lr=args.lr, weight_decay=args.weight_decay)
    step = 0
    ck = out / "checkpoint.pt"
    if ck.exists():
        state = torch.load(ck, map_location=device, weights_only=True)
        if frozen_width and (state.get("config") != cfg or not 0 <= state.get("step", -1) <= total_steps):
            raise RuntimeError("guarded resume checkpoint config/step mismatch")
        net.load_state_dict(state["model"])
        opt.load_state_dict(state["optimizer"])
        step = state["step"]
        print(f"resumed at step {step}/{total_steps}", flush=True)
    elif args.init_checkpoint:
        # Warm start (N3 from N2): weights only, fresh optimizer and schedule. Same checks as Codex' implementation.
        init_state = torch.load(args.init_checkpoint, map_location=device, weights_only=True)
        init_cfg = init_state.get("config", {})
        want = {1: "BT-A1", 2: "BT-A2", 3: "BT-A3"}[args.arch]
        # an A1 checkpoint may seed an A2 net (function-preserving, see widen_to_kb); everything else must match exactly
        ok_arch = init_cfg.get("arch") == want or (want == "BT-A2" and init_cfg.get("arch") == "BT-A1" and args.bucket_scheme == 0) or (want == "BT-A3" and init_cfg.get("arch") == "BT-A2")
        if (not ok_arch or init_cfg.get("hidden") != args.hidden or init_cfg.get("qat") != args.qat
                or bool(init_cfg.get("residual")) != bool(args.residual)
                or init_cfg.get("bucket_scheme", 0) != args.bucket_scheme):
            raise SystemExit("initial checkpoint rejected: arch, hidden size, QAT, residual mode or output bucket scheme differs")
        if "model" not in init_state or "ft.weight" not in init_state["model"]:
            raise SystemExit("initial checkpoint rejected: missing model weights")
        model_state = init_state["model"]
        if want == "BT-A2" and init_cfg.get("arch") == "BT-A1":
            model_state = widen_to_kb(model_state)
        if want == "BT-A3" and init_cfg.get("arch") == "BT-A2":
            model_state = mirror_init_from_a2(model_state)   # approximate warm start, NOT function preserving (see docstring)
        if net.virtual and "vft" not in model_state:
            model_state = dict(model_state); model_state["vft"] = torch.zeros(NUM_FEATURES, args.hidden, device=model_state["ft.weight"].device)   # function-preserving start (virtual rows = 0)
        net.load_state_dict(model_state, strict=True)
        print(f"initialized model from checkpoint sha256={init_sha}", flush=True)
        if getattr(args, "load_init_optimizer", False):
            if "optimizer" in init_state and not (want == "BT-A2" and init_cfg.get("arch") == "BT-A1") and not (want == "BT-A3" and init_cfg.get("arch") == "BT-A2"):
                opt.load_state_dict(init_state["optimizer"])
                for grp in opt.param_groups:  # keep this run's decay; lr is set every step from the schedule
                    grp["weight_decay"] = args.weight_decay
                print("loaded AdamW moments from the init checkpoint (step counter/schedule stay fresh)", flush=True)
            else:
                print("WARNING: --load-init-optimizer: init checkpoint has no usable optimizer state (best.pt has none; use checkpoint.pt); fresh optimizer", flush=True)
    frozen = None
    if frozen_width:
        frozen = FrozenTeacherPrefix(net, frozen_width, pinned["model"])
        del pinned
        print(f"frozen teacher prefix: {frozen_width}/{args.hidden}", flush=True)
    metrics = out / "metrics.jsonl"

    def log(rec):
        with open(metrics, "a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")

    ema = None
    if getattr(args, "ema", 0.0) > 0:
        ema = state["ema"] if (ck.exists() and "ema" in state) else {k: v.detach().clone() for k, v in net.state_dict().items()}
        ema = {k: v.to(device) for k, v in ema.items()}

    def ema_update():
        d = args.ema
        with torch.no_grad():
            for k, v in net.state_dict().items(): ema[k].mul_(d).add_(v.detach(), alpha=1 - d)

    def val_ema():
        backup = {k: v.detach().clone() for k, v in net.state_dict().items()}
        net.load_state_dict(ema); v = evaluate_split(net, val_data, args.wdl_lambda, device); net.load_state_dict(backup); return v

    def save():
        if frozen is not None:
            frozen.verify()
        atomic_save({"model": net.state_dict(), "optimizer": opt.state_dict(), "step": step, "config": cfg, **({"ema": ema} if ema is not None else {})}, ck)

    best_val = math.inf
    if args.save_best and (out / "best.pt").exists():
        previous_best = torch.load(out / "best.pt", map_location="cpu", weights_only=True)
        if frozen is not None:
            if previous_best.get("config") != cfg or not previous_best.get("teacher_guard", {}).get("pass_guard"):
                raise RuntimeError("previous best checkpoint was not guarded")
        best_val = previous_best["val_loss"]
        del previous_best
    from n7_overfit import OverfitMonitor, replay   # owner 2026-12-22: warn / stop / lower the rate when validation gets worse
    overfit = OverfitMonitor(patience=args.early_stop_patience, warn=args.overfit_warn, min_delta=args.min_delta, lr_patience=args.lr_plateau_patience)
    if metrics.exists():   # resumed run: rebuild the state from the recorded validation losses
        replay(overfit, [json.loads(line) for line in metrics.read_text().splitlines()], step)
    t0 = time.time()
    # The permutation depends only on seed and epoch, not the batch index.
    # Cache it instead of rebuilding N indices for every optimizer step.
    # Resume in mid-epoch regenerates exactly the same order once.
    cached_epoch = -1
    perm = None
    # quiet-night duty cycle (owner order 2026-12-19, tonight only): the night governor writes <work>/gen2-run/auto/train_duty.json {"duty": 0.35, "valid_until": epoch};
    # the GPU then works ~35 % of the time (sleep after each step). Same batches, same order, same arithmetic - only wall time changes. No file / expired = off.
    # BT_TRAIN_DUTY_FILE overrides the path (tests). duty 0 = "no GPU training now": the trainer waits in place (no exit, nothing lost).
    duty_file = Path(os.environ.get("BT_TRAIN_DUTY_FILE") or Path(__file__).resolve().parents[2] / "gen2-run" / "auto" / "train_duty.json")
    duty = 1.0

    def read_duty():
        try:
            d = json.loads(duty_file.read_text(encoding="utf-8-sig"))
            if time.time() > float(d["valid_until"]): return 1.0
            return min(1.0, max(0.0, float(d["duty"])))
        except Exception:
            return 1.0
    while step < total_steps:
        _ts = time.perf_counter()
        if step % 50 == 0:
            duty = read_duty()
            while duty <= 0.0:  # quiet night without GPU training: wait (GPU idle, memory held), continue as soon as the file is gone/expired/positive
                time.sleep(30); duty = read_duty()
        epoch, k = divmod(step, steps_per_epoch)
        if resident:
            ids = torch.from_numpy(shuffle.indices_at(epoch,k)).to(device)
            rec = resident_data[ids]
        elif stream_rows:
            rec = torch.from_numpy(shuffle.batch_at(epoch,k)).to(device)
        else:
            if cached_epoch != epoch:
                # Drop the old tensor before allocating the next full permutation.
                perm = None
                g = torch.Generator().manual_seed(args.seed * 1000003 + epoch)
                perm = torch.randperm(n, generator=g)
                cached_epoch = epoch
            batch_idx = perm[k * args.batch:(k + 1) * args.batch]
            rec = train_data[batch_idx.to(train_data.device)].to(device)
        d = decode(rec, args.arch, args.bucket_scheme, need_classical=args.residual)
        for grp in opt.param_groups:
            grp["lr"] = overfit.lr_scale * lr_scaled(step, total_steps, args.lr, args.lr_final_ratio, getattr(args, "warmup_steps", 0))
        opt.zero_grad(set_to_none=True)
        loss = (teacher_anchored_loss(net, d, args.wdl_lambda, frozen_width, args.teacher_anchor)
                if frozen is not None else loss_of(net, d, args.wdl_lambda))
        if frozen is not None and not torch.isfinite(loss):
            raise RuntimeError("nonfinite guarded training loss")
        loss.backward()
        if frozen is not None:
            frozen.mask_grads()
        opt.step()
        net.clip_()
        if ema is not None: ema_update()
        if frozen is not None:
            frozen.restore()
        step += 1
        if duty < 1.0:
            torch.cuda.synchronize()
            time.sleep(max(0.0, (time.perf_counter() - _ts) * (1.0 / duty - 1.0)))
        if step % args.log_every == 0:
            log({"step": step, "epoch": epoch, "train_loss": loss.item(), "lr": opt.param_groups[0]["lr"],
                 "elapsed_s": round(time.time() - t0, 1)})
        if step % steps_per_epoch == 0:
            guard = None
            if frozen is not None:
                frozen.verify()
                guard = evaluate_teacher_guard(net, val_data, args.wdl_lambda, device, frozen_width,
                                               args.teacher_drift_cp, args.teacher_max_drift_cp)
                vl = guard["candidate_loss"]
                print("teacher_guard " + json.dumps(guard, sort_keys=True), flush=True)
            else:
                vl = evaluate_split(net, val_data, args.wdl_lambda, device)
            log({"step": step, "epoch": epoch + 1, "val_loss": vl,
                 **({"teacher_guard": guard} if guard is not None else {})})
            print(f"epoch {epoch + 1}/{args.epochs}: val_loss {vl:.6f} (step {step}, {time.time() - t0:.0f} s)", flush=True)
            if ema is not None:
                ve = val_ema(); log({"step": step, "epoch": epoch + 1, "val_loss_ema": ve}); print(f"  ema val_loss {ve:.6f}", flush=True)
                atomic_save({"model": {k: v.detach().cpu() for k, v in ema.items()}, "step": step, "val_loss": ve, "config": cfg}, out / "ema-last.pt")
                if getattr(args, "save_every_epoch", False): atomic_save({"model": {k: v.detach().cpu() for k, v in ema.items()}, "step": step, "val_loss": ve, "config": cfg}, out / f"epoch-{epoch + 1:02d}-ema.pt")
            save()
            if getattr(args, "save_every_epoch", False):
                atomic_save({"model": net.state_dict(), "step": step, "val_loss": vl, "config": cfg}, out / f"epoch-{epoch + 1:02d}.pt")
            if args.save_best and vl < best_val and (guard is None or guard["pass_guard"]):
                best_val = vl
                atomic_save({"model": net.state_dict(), "step": step, "val_loss": vl, "config": cfg,
                             **({"teacher_guard": guard} if guard is not None else {})}, out / "best.pt")
            verdict = overfit.update(epoch + 1, vl)
            log({"step": step, "overfit": verdict})
            for message in verdict["messages"]: print(message, flush=True)
            if verdict["stop"]:
                break
        elif args.checkpoint_every and step % args.checkpoint_every == 0:
            save()
        if args.stop_after_steps and step >= args.stop_after_steps:
            save()
            print(f"stopped at step {step} on request (resume with the same command)", flush=True)
            return
    save()
    if frozen is not None and not (out / "best.pt").exists():
        print("NO GUARDED CANDIDATE: retain original teacher BNN; do not export checkpoint.pt", flush=True)
    print("training finished", flush=True)


def require_power_limit(device):
    """owner 2026-12-22: defence in depth for direct calls - a CUDA training only starts at the required power limit"""
    if str(device).startswith("cuda"):
        import n7_power
        ok, msg = n7_power.check()
        if not ok:
            raise SystemExit(f"GPU training not started: {msg}")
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
    p.add_argument("--allow-single-colour", action="store_true", help="train although one side to move dominates the pack")
    p.add_argument("--save-best", action="store_true", help="also keep best.pt = the epoch with the lowest validation loss (model selection on validation)")
    p.add_argument("--residual", action="store_true",
                   help="experiment H: train the net on label - classical evaluation (the engine adds the classical evaluation: EvalMode=hybrid)")
    p.add_argument("--arch", type=int, choices=(1, 2, 3), default=1, help="1 = BT-A1 (768 features), 2 = BT-A2 (8 king buckets x 768; N4), 3 = BT-A3 (N7-A: same size, horizontal king mirroring)")
    p.add_argument("--bucket-scheme", type=int, choices=(0, 1), default=0, help="output buckets: 0 piece count, 1 non-pawn material (needs --arch 2)")
    p.add_argument("--init-checkpoint", type=Path, help="warm-start model weights from a compatible checkpoint (optimizer and schedule start fresh)")
    p.add_argument("--freeze-teacher-hidden", type=int, default=0,
                   help="freeze old feature columns, output halves and bias in an active-widened QAT initialization")
    p.add_argument("--teacher-bnn", type=Path, help="exact teacher BNN required with --freeze-teacher-hidden")
    p.add_argument("--teacher-anchor", type=float, default=.25, help="probability-space teacher drift penalty")
    p.add_argument("--teacher-drift-cp", type=float, default=150, help="validation: at most 5 percent may drift beyond this")
    p.add_argument("--teacher-max-drift-cp", type=float, default=500, help="validation: maximum allowed single-position drift")
    p.add_argument("--qat", action="store_true", help="train with the exporter's QA/QB fake-quantisation grids")
    p.add_argument("--wdl-lambda", type=float, default=None, help="game-result target weight; defaults to 0 for guarded residual, legacy .25 otherwise. Explicit .25 is a matched-experiment control.")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--device", default="cpu")
    p.add_argument("--owner-approved-gpu", action="store_true", help="only after the owner's explicit go-ahead")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--log-every", type=int, default=50)
    p.add_argument("--checkpoint-every", type=int, default=0, help="steps between mid-epoch checkpoints (0 = per epoch only)")
    p.add_argument("--train-shard-limit", type=int, default=0, help="use only the first K training shards (learning-curve runs); 0 = all")
    p.add_argument("--stream-chunk-rows", type=int, default=0, help="experimental mmap chunk shuffle; multiple of batch; 0 = original exact shuffle")
    p.add_argument("--resident-chunk-shuffle", action="store_true", help="optional CUDA raw-pack cache; preserves chunk-v1 batch order and resumption")
    p.add_argument("--warmup-steps", type=int, default=0, help="linear lr warmup over the first N steps (0 = off, unchanged behaviour)")
    p.add_argument("--early-stop-patience", type=int, default=0, help="stop after this many epochs without a real validation improvement (0 = never)")
    p.add_argument("--overfit-warn", type=int, default=3, help="warn after this many such epochs")
    p.add_argument("--min-delta", type=float, default=0.001, help="relative change of the validation loss that counts (noise band)")
    p.add_argument("--lr-plateau-patience", type=int, default=0, help="halve the learning rate every N such epochs (0 = off)")
    p.add_argument("--save-every-epoch", action="store_true", help="also keep epoch-XX.pt (model, step, val_loss) after every epoch for later fixed-node selection")
    p.add_argument("--load-init-optimizer", action="store_true", help="with --init-checkpoint: also load AdamW moments if the checkpoint has them (checkpoint.pt does, best.pt does not); schedule and step stay fresh")
    p.add_argument("--virtual-features", action="store_true", help="BT-A2/A3 only: training-only shared feature rows (factorisation); fold with tools/n7_fold_virtual.py before export. Default off")
    p.add_argument("--ema", type=float, default=0.0, help="exponential moving average of the weights with this decay per step (e.g. 0.9999); keeps ema-last.pt (+ epoch-XX-ema.pt with --save-every-epoch) and logs val_loss_ema. Default off")
    p.add_argument("--stop-after-steps", type=int, default=0, help="testing: stop (with checkpoint) after this global step")
    args = p.parse_args()
    require_power_limit(args.device)
    train(args)


if __name__ == "__main__":
    main()



