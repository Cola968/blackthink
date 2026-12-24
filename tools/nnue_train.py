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
KING_BUCKETS = 8                                  # BT-A2 (docs/V0.5/N4-ARCH.md): 8 king buckets x 768 features
NUM_FEATURES_KB, PAD_KB = NUM_FEATURES * KING_BUCKETS, NUM_FEATURES * KING_BUCKETS
PAWN_FEATURES = 276                               # BT-A3 (docs/V0.5/N5-DESIGN.md): A2 + pawn-structure features; src/nnue.cpp pawn_feature_set is the reference
NUM_FEATURES_PF = NUM_FEATURES_KB + PAWN_FEATURES
PAD_PF = NUM_FEATURES_PF
PAWN_SLOTS = 48                                   # at most 8 pawns per group and 6 groups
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
    files = [f for f in manifest["files"] if f["split"] == split][:max_shards or None]
    if not files:
        raise ValueError(f"pack has no '{split}' shards")
    # Validate advertised lengths before allocating, then read each shard into
    # its final slice. Hash the exact bytes that are actually used for training.
    total = 0
    for f in files:
        size = 32 * f["rows"]
        if size < 0 or (pack_dir / f["file"]).stat().st_size != size:
            raise ValueError(f"shard size mismatch: {f['file']}")
        total += size
    data = np.empty(total, dtype=np.uint8)
    offset = 0
    for f in files:
        size = 32 * f["rows"]
        view = memoryview(data[offset:offset + size])
        with (pack_dir / f["file"]).open("rb") as stream:
            filled = 0
            while filled < size:
                got = stream.readinto(view[filled:])
                if not got:
                    raise ValueError(f"shard size mismatch: {f['file']}")
                filled += got
            if stream.read(1):
                raise ValueError(f"shard size mismatch: {f['file']}")
        if hashlib.sha256(view).hexdigest() != f["sha256"]:
            raise ValueError(f"shard checksum mismatch: {f['file']}")
        offset += size
    return data.reshape(-1, 32)


def _shift(g, dr, df):
    """out[b, r, f] = g[b, r + dr, f + df], zero outside the board. g: (B, 8, 8) bool."""
    out = torch.zeros_like(g)
    r0, r1 = max(0, -dr), 8 - max(0, dr)
    f0, f1 = max(0, -df), 8 - max(0, df)
    out[:, r0:r1, f0:f1] = g[:, r0 + dr:r1 + dr, f0 + df:f1 + df]
    return out


def pawn_feature_indices(own_g, opp_g):
    """BT-A3 pawn-structure features from oriented pawn grids (B, 8, 8) [rank, file], own side moving north. Returns (B, PAWN_SLOTS) indices
    (ascending, PAD_PF padding). Definitions are those of nnue::pawn_feature_set in src/nnue.cpp."""
    B = own_g.shape[0]
    dev = own_g.device
    mid = torch.zeros(8, 8, dtype=torch.bool, device=dev)
    mid[1:7] = True
    pos = torch.arange(64, device=dev).view(8, 8)
    rank = torch.arange(8, device=dev).view(8, 1).expand(8, 8)
    file = torch.arange(8, device=dev).view(1, 8).expand(8, 8)
    def_own = own_g & (_shift(own_g, -1, -1) | _shift(own_g, -1, 1)) & mid
    def_opp = opp_g & (_shift(opp_g, 1, -1) | _shift(opp_g, 1, 1)) & mid
    ph_own = own_g & _shift(own_g, 0, 1) & mid
    ph_opp = opp_g & _shift(opp_g, 0, 1) & mid
    d_opp = (opp_g | _shift(opp_g, 0, 1) | _shift(opp_g, 0, -1)).long()
    ahead = torch.flip(torch.cumsum(torch.flip(d_opp, [1]), 1), [1]) - d_opp          # opponent pawns on ranks > r in files f-1..f+1
    pass_own = own_g & (ahead == 0) & mid
    d_own = (own_g | _shift(own_g, 0, 1) | _shift(own_g, 0, -1)).long()
    below = torch.cumsum(d_own, 1) - d_own                                            # own pawns on ranks < r in files f-1..f+1
    pass_opp = opp_g & (below == 0) & mid
    i48 = pos - 8                                                                     # (rank - 1) * 8 + file
    i42 = (rank - 1) * 7 + file
    groups = [(def_own, 0, i48), (def_opp, 48, i48), (ph_own, 96, i42), (ph_opp, 138, i42), (pass_own, 180, i48), (pass_opp, 228, i48)]
    cols = [torch.where(m, NUM_FEATURES_KB + base + idx.unsqueeze(0), torch.full((B, 8, 8), PAD_PF, device=dev)).reshape(B, 64) for m, base, idx in groups]
    return torch.sort(torch.cat(cols, dim=1), dim=1)[0][:, :PAWN_SLOTS]


def decode(rec, arch=1, scheme=0, *, include_classical=True):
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
        bucket = ((ko >> 3) >> 1) * 2 + ((ko & 7) >> 2)           # 4 rank pairs x 2 board halves; no mirroring (exact A1 widening)
        f = bucket.unsqueeze(1) * 768 + rel * 384 + typ * 64 + osq
        if arch == 2:
            return torch.where(valid, f, torch.full_like(code, PAD_KB))
        pawn = valid & (typ == 0)
        pe = persp.unsqueeze(1)
        def grid(m):
            return torch.zeros(B, 64, dtype=torch.bool, device=dev).scatter(1, osq, m).view(B, 8, 8)
        pf = pawn_feature_indices(grid(pawn & (color == pe)), grid(pawn & (color != pe)))
        return torch.cat([torch.where(valid, f, torch.full_like(code, PAD_PF)), pf], dim=1)

    if scheme == 1:
        npm = (torch.tensor(_NPM, device=dev)[typ] * valid.long()).sum(1)
        out_bucket = (npm // 8).clamp(0, BUCKETS - 1)
    else:
        out_bucket = ((bits.sum(1) - 2) // 4).clamp(0, BUCKETS - 1)
    decoded = {"f_stm": feats(stm), "f_nstm": feats(1 - stm), "bucket": out_bucket,
               "score": score.float(), "wdl": r[:, 26], "pieces": bits.sum(1)}
    if include_classical:
        decoded["classical"] = classical_cp(color, typ, valid, sq.expand(B, 64), stm)
    return decoded


# ------------------------------------------------------------------ model
class BTNet(torch.nn.Module):
    def __init__(self, hidden, seed, qat=False, residual=False, arch=1, scheme=0, activation=1, factorize=False):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.hidden = hidden
        self.arch, self.scheme = arch, scheme
        self.activation = activation                       # 1 = SCReLU (c^2), 2 = pairwise (first half x second half; BT-A2 only)
        if activation == 2 and (arch < 2 or hidden % 32):
            raise ValueError("pairwise activation needs --arch 2 and a hidden size divisible by 32")
        l1_in = hidden if activation == 2 else 2 * hidden
        nf = {1: NUM_FEATURES, 2: NUM_FEATURES_KB, 3: NUM_FEATURES_PF}[arch]
        self.nf = self.pad = nf
        self.qat = qat
        self.residual = residual  # prediction = classical evaluation + net (experiment H); the exported net is only the residual
        w0 = torch.randn(nf + 1, hidden, generator=g) * 0.08
        w0[nf] = 0
        self.ft = torch.nn.EmbeddingBag(nf + 1, hidden, mode="sum", padding_idx=nf, _weight=w0)
        self.factorize = bool(factorize)
        if self.factorize:
            if arch != 2:
                raise ValueError("feature factorization needs --arch 2 (king buckets)")
            # Virtual feature: one un-bucketed 768 x hidden table shared by all king buckets (trained with every position, whatever the king bucket).
            # Effective weight of bucket row (b, f) = ft.weight[b*768+f] + factor[f]; export folds it into ft.weight, so the engine and the Q3 contract are unchanged.
            self.factor = torch.nn.Parameter(torch.zeros(NUM_FEATURES, hidden))
        self.b0 = torch.nn.Parameter(torch.zeros(hidden))
        self.w1 = torch.nn.Parameter(torch.randn(BUCKETS, l1_in, generator=g) * (0.5 / math.sqrt(hidden)))
        self.b1 = torch.nn.Parameter(torch.zeros(BUCKETS))

    def eff_w(self):
        """Feature-transformer weight as the engine sees it (factor folded in); the pad row stays zero."""
        if not self.factorize:
            return self.ft.weight
        w = self.ft.weight
        return torch.cat([w[:self.nf] + self.factor.repeat(KING_BUCKETS, 1), w[self.nf:]], dim=0)

    def grid_params(self):
        """(ft.weight, b0, w1, b1) on the export grids with straight-through gradients. The rounding decision is taken in float64
        exactly like nnue_export.quantise (numpy rint on float64(weight) * scale, ties to even), so the grid used in training is the
        grid that is exported."""
        def fake_quant(x, scale):
            k = torch.round(x.detach().double() * scale)
            return x + (k.to(x.dtype) / scale - x).detach()

        return (fake_quant(self.eff_w(), QA), fake_quant(self.b0, QA), fake_quant(self.w1, QB),
                fake_quant(self.b1, QA * QA * QB))

    def act(self, pre):
        c = torch.clamp(pre, 0, 1)
        if self.activation == 2:
            h = c.shape[1] // 2
            return c[:, :h] * c[:, h:]
        return c ** 2

    def forward(self, f_stm, f_nstm, bucket, qat=None):
        """qat=None: the net's own mode; True: weights on the export grids (what the integer engine computes, up to the final
        truncation); False: plain float weights."""
        if self.qat if qat is None else qat:
            w0, bias0, w1, bias1 = self.grid_params()
            a0 = torch.nn.functional.embedding_bag(f_stm, w0, None, mode="sum", padding_idx=self.pad)
            b0 = torch.nn.functional.embedding_bag(f_nstm, w0, None, mode="sum", padding_idx=self.pad)
            a = self.act(a0 + bias0)
            b = self.act(b0 + bias0)
            return (torch.cat([a, b], dim=1) * w1[bucket]).sum(1) + bias1[bucket]
        if self.factorize:
            w0 = self.eff_w()
            a = self.act(torch.nn.functional.embedding_bag(f_stm, w0, None, mode="sum", padding_idx=self.pad) + self.b0)
            b = self.act(torch.nn.functional.embedding_bag(f_nstm, w0, None, mode="sum", padding_idx=self.pad) + self.b0)
        else:
            a = self.act(self.ft(f_stm) + self.b0)
            b = self.act(self.ft(f_nstm) + self.b0)
        h = torch.cat([a, b], dim=1)
        return (h * self.w1[bucket]).sum(1) + self.b1[bucket]  # "out"; centipawns = out * SCALE

    @torch.no_grad()
    def clip_(self):
        self.ft.weight.clamp_(-CLIP, CLIP)
        self.ft.weight[self.pad].zero_()
        if self.factorize:
            self.factor.clamp_(-CLIP, CLIP)
        self.b0.clamp_(-CLIP, CLIP)
        self.w1.clamp_(-CLIP, CLIP)


def warm_start_rejection(init_cfg, want, args):
    """Why a warm-start checkpoint may NOT seed this run (None = compatible). T04a/HYP03: the king-bucket scheme must be identical (a scheme change moves
    every feature row, so copied weights would silently be garbage); an A1/A2 checkpoint may seed A2/A3 only by the function-preserving widening, which exists
    for bucket scheme 0 only; everything else must match exactly."""
    have = init_cfg.get("arch", "BT-A1")
    ok_arch = have == want or (want == "BT-A2" and have == "BT-A1" and args.bucket_scheme == 0) or (
        want == "BT-A3" and have in ("BT-A1", "BT-A2") and args.bucket_scheme == 0)
    if int(init_cfg.get("bucket_scheme", 0)) != args.bucket_scheme:
        return f"bucket_scheme {int(init_cfg.get('bucket_scheme', 0))} (checkpoint) != {args.bucket_scheme} (run)"
    if not ok_arch:
        return f"{have} cannot seed {want} with bucket_scheme {args.bucket_scheme} (A1/A2 -> A2/A3 widening is defined for bucket_scheme 0 only)"
    if init_cfg.get("activation", "screlu") != args.activation: return "activation differs"
    if init_cfg.get("hidden") != args.hidden: return f"hidden {init_cfg.get('hidden')} != {args.hidden}"
    if init_cfg.get("qat") != args.qat: return "QAT mode differs"
    if bool(init_cfg.get("residual")) != bool(args.residual): return "residual mode differs"
    if bool(init_cfg.get("factorize")) and not args.factorize: return "a factorised checkpoint cannot seed an unfactorised run"
    return None


def widen_to_kb(state):
    """BT-A1 weights -> BT-A2 weights computing exactly the same function: every king bucket starts as a copy of the 768 A1 rows
    (the pad row stays zero). Output weights and biases are unchanged (output-bucket scheme 0 is the same piece-count rule)."""
    w = state["ft.weight"]
    out = dict(state)
    out["ft.weight"] = torch.cat([w[:NUM_FEATURES].repeat(KING_BUCKETS, 1), w[NUM_FEATURES:]], dim=0)
    return out


def fold_factor(state):
    """State dict of a factorized net -> state dict with the factor folded into ft.weight (what the exporter quantises). No-op without a factor."""
    if "factor" not in state:
        return state
    out = {k: v for k, v in state.items() if k != "factor"}
    w = state["ft.weight"]
    nf = w.shape[0] - 1
    out["ft.weight"] = torch.cat([w[:nf] + state["factor"].repeat(nf // state["factor"].shape[0], 1), w[nf:]], dim=0)
    return out


def widen_to_pf(state):
    """BT-A2 weights -> BT-A3 weights computing exactly the same function: the 276 pawn-feature rows start at zero (the pad row moves behind them)."""
    w = state["ft.weight"]
    out = dict(state)
    out["ft.weight"] = torch.cat([w[:NUM_FEATURES_KB], torch.zeros(PAWN_FEATURES, w.shape[1], dtype=w.dtype), w[NUM_FEATURES_KB:]], dim=0)
    return out


def targets(d, lam):
    soft = torch.sigmoid(d["score"] / SCALE)
    known = d["wdl"] != WDL_UNKNOWN
    wdl = d["wdl"].float() / 2.0
    return torch.where(known, lam * wdl + (1 - lam) * soft, soft)


def predict(net, d):
    """Network output in 'out' units (cp = out * SCALE); for a residual net the classical evaluation is added."""
    out = net(d["f_stm"], d["f_nstm"], d["bucket"])
    return out + d["classical"] / SCALE if getattr(net, "residual", False) else out


def loss_of(net, d, lam):
    return ((torch.sigmoid(predict(net, d)) - targets(d, lam)) ** 2).mean()


@torch.no_grad()
def evaluate_split(net, data, lam, device, batch=65536):
    total, n = 0.0, 0
    for s in range(0, data.shape[0], batch):
        d = decode(data[s:s + batch].to(device), getattr(net, "arch", 1), getattr(net, "scheme", 0),
                   include_classical=getattr(net, "residual", False))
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
    init_sha = sha256_file(args.init_checkpoint) if args.init_checkpoint else None
    cfg = {"hidden": args.hidden, "seed": args.seed, "batch": args.batch, "epochs": args.epochs, "lr": args.lr,
           "lr_final_ratio": args.lr_final_ratio, "weight_decay": args.weight_decay, "lambda": args.wdl_lambda,
           "qat": args.qat,
           **({"residual": True} if args.residual else {}),
           **({"bucket_scheme": args.bucket_scheme} if args.arch >= 2 else {}),
           **({"activation": "pairwise"} if args.activation == "pairwise" else {}),
           **({"factorize": True} if args.factorize else {}),
           **({"init_checkpoint_sha256": init_sha} if init_sha else {}),  # same key as Codex' warm-start trainer (PR #16)
           "pack_manifest_sha256": pack_manifest, "train_shard_limit": args.train_shard_limit, "arch": {1: "BT-A1", 2: "BT-A2", 3: "BT-A3"}[args.arch], "device_type": device.type, "torch": str(torch.__version__)}
    cfg_path = out / "config.json"
    if cfg_path.exists():
        if json.loads(cfg_path.read_text()) != cfg:
            raise SystemExit("resume rejected: configuration, pack or torch version differs from this run directory")
    else:
        cfg_path.write_text(json.dumps(cfg, sort_keys=True, indent=1))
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
    if args.activation == "pairwise" and (args.arch < 2 or args.hidden % 32):
        raise SystemExit("pairwise activation needs --arch 2 and a hidden size divisible by 32")
    if args.arch == 1 and args.bucket_scheme != 0:
        raise SystemExit("bucket scheme 1 needs --arch 2")
    net = BTNet(args.hidden, args.seed, qat=args.qat, residual=args.residual, arch=args.arch, scheme=args.bucket_scheme,
                activation=2 if args.activation == "pairwise" else 1, factorize=args.factorize).to(device)
    opt = torch.optim.AdamW([net.ft.weight, net.b0, net.w1, net.b1] + ([net.factor] if args.factorize else []), lr=args.lr, weight_decay=args.weight_decay)
    step = 0
    ck = out / "checkpoint.pt"
    if ck.exists():
        state = torch.load(ck, map_location=device, weights_only=True)
        net.load_state_dict(state["model"])
        opt.load_state_dict(state["optimizer"])
        step = state["step"]
        print(f"resumed at step {step}/{total_steps}", flush=True)
    elif args.init_checkpoint:
        # Warm start (N3 from N2): weights only, fresh optimizer and schedule. Same checks as Codex' implementation.
        init_state = torch.load(args.init_checkpoint, map_location=device, weights_only=True)
        init_cfg = init_state.get("config", {})
        want = {1: "BT-A1", 2: "BT-A2", 3: "BT-A3"}[args.arch]
        why = warm_start_rejection(init_cfg, want, args)
        if why: raise SystemExit("initial checkpoint rejected: " + why)
        if "model" not in init_state or "ft.weight" not in init_state["model"]:
            raise SystemExit("initial checkpoint rejected: missing model weights")
        model_state = init_state["model"]
        if want in ("BT-A2", "BT-A3") and init_cfg.get("arch") == "BT-A1":
            model_state = widen_to_kb(model_state)
        if want == "BT-A3" and init_cfg.get("arch") in ("BT-A1", "BT-A2"):
            model_state = widen_to_pf(model_state)
        if args.factorize and "factor" not in model_state:
            model_state = {**model_state, "factor": torch.zeros(NUM_FEATURES, args.hidden)}
        net.load_state_dict(model_state, strict=True)
        print(f"initialized model from checkpoint sha256={init_sha}", flush=True)
    metrics = out / "metrics.jsonl"

    def log(rec):
        with open(metrics, "a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")

    def save():
        atomic_save({"model": net.state_dict(), "optimizer": opt.state_dict(), "step": step, "config": cfg}, ck)

    best_val = math.inf
    if args.save_best and (out / "best.pt").exists():
        best_val = torch.load(out / "best.pt", map_location="cpu", weights_only=True)["val_loss"]
    t0 = time.time()
    # The epoch permutation depends only on seed and epoch, not the batch.
    # Recreate it once on resume (including a mid-epoch resume), then reuse it.
    order_epoch = -1
    perm = None
    while step < total_steps:
        epoch, k = divmod(step, steps_per_epoch)
        if epoch != order_epoch:
            g = torch.Generator().manual_seed(args.seed * 1000003 + epoch)
            perm = torch.randperm(n, generator=g)
            order_epoch = epoch
        batch_idx = perm[k * args.batch:(k + 1) * args.batch]
        d = decode(train_data[batch_idx.to(train_data.device)].to(device), args.arch, args.bucket_scheme,
                   include_classical=args.residual)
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
            save()
            if args.save_best and vl < best_val:
                best_val = vl
                atomic_save({"model": net.state_dict(), "step": step, "val_loss": vl, "config": cfg}, out / "best.pt")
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
    p.add_argument("--save-best", action="store_true", help="also keep best.pt = the epoch with the lowest validation loss (model selection on validation)")
    p.add_argument("--residual", action="store_true",
                   help="experiment H: train the net on label - classical evaluation (the engine adds the classical evaluation: EvalMode=hybrid)")
    p.add_argument("--arch", type=int, choices=(1, 2, 3), default=1, help="1 = BT-A1 (768 features), 2 = BT-A2 (8 king buckets x 768; N4), 3 = BT-A3 (A2 + 276 pawn-structure features; N5)")
    p.add_argument("--bucket-scheme", type=int, choices=(0, 1), default=0, help="output buckets: 0 piece count, 1 non-pawn material (needs --arch 2)")
    p.add_argument("--factorize", action="store_true", help="feature factorization: shared un-bucketed PSQ table added to every king bucket (needs --arch 2); folded at export")
    p.add_argument("--activation", choices=("screlu", "pairwise"), default="screlu", help="pairwise needs --arch 2 and hidden divisible by 32")
    p.add_argument("--init-checkpoint", type=Path, help="warm-start model weights from a compatible checkpoint (optimizer and schedule start fresh)")
    p.add_argument("--qat", action="store_true", help="train with the exporter's QA/QB fake-quantisation grids")
    p.add_argument("--wdl-lambda", type=float, default=0.25, help="weight of the game result in the target (unknown results use 0)")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--device", default="cpu")
    p.add_argument("--owner-approved-gpu", action="store_true", help="only after the owner's explicit go-ahead")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--log-every", type=int, default=50)
    p.add_argument("--checkpoint-every", type=int, default=0, help="steps between mid-epoch checkpoints (0 = per epoch only)")
    p.add_argument("--train-shard-limit", type=int, default=0, help="use only the first K training shards (learning-curve runs); 0 = all")
    p.add_argument("--stop-after-steps", type=int, default=0, help="testing: stop (with checkpoint) after this global step")
    train(p.parse_args())


if __name__ == "__main__":
    main()


