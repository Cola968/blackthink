#!/usr/bin/env python3
"""Quantise a trained BT-A1 checkpoint into a BTNN file (docs/V0.5/CONTRACT.md sections 1-3) and report float-vs-quantised error.

Also contains the *Python reference implementation of the quantised network* (integer arithmetic exactly as in the contract).
It is independent of the C++ engine: tests/test_nnue_train.py compares it with the engine's `eval` output for the same file, which
cross-checks file layout, feature mapping (via Codex's tools/nnue_features.py oracle) and inference bit for bit.
"""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nnue_train as nt  # noqa: E402
from nnue_engine_batch import engine_evals, record_fen

HEADER = 128
QA, QB, SCALE, EVAL_LIMIT = nt.QA, nt.QB, nt.SCALE, 20000
D = QA * QA * QB
ACC_TERMS, L1_MAX = 40, 128


class QNet:
    """Quantised network as integer numpy arrays: w0 (768+1 pad row, H) int16, b0 (H), w1 (8, 2H), b1 (8) int32."""

    def __init__(self, w0, b0, w1, b1, provenance=b"\0" * 32, scheme=0, activation=1):
        self.nf = w0.shape[0]                                   # 768 (BT-A1) or 6144 (BT-A2, king buckets)
        if self.nf not in (nt.NUM_FEATURES, nt.NUM_FEATURES_KB):
            raise ValueError("unsupported feature count")
        self.arch = 2 if self.nf == nt.NUM_FEATURES_KB else 1
        self.activation = 2 if w1.shape[1] == w0.shape[1] else 1   # pairwise nets have H (not 2H) inputs per output bucket
        self.scheme = scheme                                    # output-bucket scheme (A2 only; stored in the header flags)
        self.w0 = np.zeros((self.nf + 1, w0.shape[1]), dtype=np.int64)
        self.w0[:self.nf] = w0
        self.b0, self.w1, self.b1 = b0.astype(np.int64), w1.astype(np.int64), b1.astype(np.int64)
        self.hidden = w0.shape[1]
        self.provenance = provenance

    def check_bounds(self):
        """Same conditions as the engine's loader (CONTRACT.md section 2). Raises ValueError."""
        H = self.hidden
        if H % 16 or not 16 <= H <= 512:
            raise ValueError("hidden size must be a multiple of 16 in 16..512")
        for name, a, lim in (("l0w", self.w0[:self.nf], 32767), ("l0b", self.b0, 32767), ("l1w", self.w1, 32767)):
            if np.abs(a).max() > lim:
                raise ValueError(f"{name} does not fit int16")
        if np.abs(self.b1).max() > 2**31 - 1:
            raise ValueError("l1b does not fit int32")
        worst = np.abs(self.b0) + ACC_TERMS * np.abs(self.w0[:self.nf]).max(axis=0)
        if worst.max() > 32767:
            raise ValueError("accumulator overflow bound violated (hidden unit %d)" % int(worst.argmax()))
        if np.abs(self.w1).max() > L1_MAX:
            raise ValueError("output weight magnitude above 128")


def quantise(state, scheme=0):
    """state: dict of float tensors (ft.weight, b0, w1, b1) -> QNet. Rounding: nearest, ties to even (numpy rint)."""
    rint = lambda t, q: np.rint(t.detach().cpu().double().numpy() * q)  # noqa: E731
    nf = state["ft.weight"].shape[0] - 1
    w0 = rint(state["ft.weight"][:nf], QA)
    q = QNet(w0.astype(np.int64), rint(state["b0"], QA), rint(state["w1"], QB), rint(state["b1"], QA * QA * QB), scheme=scheme)
    q.check_bounds()
    return q


def payload_of(q):
    H = q.hidden
    return (q.w0[:q.nf].astype("<i2").tobytes() + q.b0.astype("<i2").tobytes() +
            q.w1.astype("<i2").tobytes() + q.b1.astype("<i4").tobytes())


def write_btnn(q, path):
    payload = payload_of(q)
    assert len(payload) == (2 * q.nf + 2 + (16 if q.activation == 2 else 32)) * q.hidden + 32
    h = bytearray(HEADER)
    a2 = q.arch == 2   # BT-A2: file version 2, arch 2, feature set 2, header flags = output-bucket scheme
    struct.pack_into("<4sIIIIIIIiiiIQ", h, 0, b"BTNN", 2 if a2 else 1, 2 if a2 else 1, 2 if a2 else 1, q.nf, q.hidden, nt.BUCKETS, q.activation, QA, QB, SCALE,
                     q.scheme if a2 else 0, len(payload))
    h[88:120] = q.provenance
    digest = hashlib.sha256(bytes(h[0:56]) + bytes(h[88:120]) + payload).digest()
    h[56:88] = digest
    Path(path).write_bytes(bytes(h) + payload)
    return digest.hex()


def read_btnn(path):
    """Independent Python loader with the same rejection rules as the engine (used by the cross-check tests)."""
    data = Path(path).read_bytes()
    if len(data) < HEADER or data[:4] != b"BTNN":
        raise ValueError("bad magic/size")
    (_, ver, arch, fset, nfeat, H, nb, act, qa, qb, scale, flags, plen) = struct.unpack_from("<4sIIIIIIIiiiIQ", data, 0)
    ok1 = (ver, arch, fset, nfeat, nb, act, qa, qb, scale, flags) == (1, 1, 1, 768, 8, 1, QA, QB, SCALE, 0)
    ok2 = (ver, arch, fset, nfeat, nb, qa, qb, scale) == (2, 2, 2, nt.NUM_FEATURES_KB, 8, QA, QB, SCALE) and flags in (0, 1) and act in (1, 2)
    if ok1 and act != 1:
        ok1 = False
    if not (ok1 or ok2):
        raise ValueError("unsupported header")
    if H % 16 or not 16 <= H <= 512 or plen != (2 * nfeat + 2 + (16 if act == 2 else 32)) * H + 32 or len(data) != HEADER + plen or any(data[120:128]):
        raise ValueError("bad sizes")
    payload = data[HEADER:]
    if hashlib.sha256(data[0:56] + data[88:120] + payload).digest() != data[56:88]:
        raise ValueError("checksum mismatch")
    o = 0
    w0 = np.frombuffer(payload, "<i2", nfeat * H, o).reshape(nfeat, H); o += nfeat * H * 2
    b0 = np.frombuffer(payload, "<i2", H, o); o += H * 2
    l1 = H if act == 2 else 2 * H
    w1 = np.frombuffer(payload, "<i2", nb * l1, o).reshape(nb, l1); o += nb * l1 * 2
    b1 = np.frombuffer(payload, "<i4", nb, o)
    q = QNet(w0, b0, w1, b1, bytes(data[88:120]), scheme=flags if ver == 2 else 0)
    q.check_bounds()
    return q


def ref_cp(q, f_stm, f_nstm, bucket):
    """Integer reference of the contract: lists of feature indices (0..767) per perspective -> centipawns."""
    a = q.b0 + q.w0[list(f_stm)].sum(axis=0)
    b = q.b0 + q.w0[list(f_nstm)].sum(axis=0)
    ca, cb = np.clip(a, 0, QA), np.clip(b, 0, QA)
    S = int((ca * ca * q.w1[bucket, :q.hidden]).sum() + (cb * cb * q.w1[bucket, q.hidden:]).sum())
    T = (S + int(q.b1[bucket])) * SCALE
    cp = abs(T) // D
    cp = cp if T >= 0 else -cp  # truncation toward zero, like C++
    return max(-EVAL_LIMIT, min(EVAL_LIMIT, cp))


def ref_cp_fen(q, fen):
    """Reference evaluation of a FEN using Codex's independent feature oracle (tools/nnue_features.py)."""
    import chess
    if q.arch == 2:  # BT-A2: reference through the trainer's own decoder on a one-record pack (independent of the C++ engine)
        import nnue_pack
        board = chess.Board(fen)
        rec = nnue_pack.pack_board(board, 0, nnue_pack.WDL_UNKNOWN, 0)
        d = nt.decode(torch.from_numpy(np.frombuffer(rec, dtype=np.uint8).copy().reshape(1, 32)), 2, q.scheme)
        return int(quantised_cp_batch(q, d)[0])
    from nnue_features import encode_fen
    f_stm, f_nstm = encode_fen(fen)
    n = len(chess.Board(fen).piece_map())
    return ref_cp(q, f_stm, f_nstm, min(7, max(0, (n - 2) // 4)))


@torch.no_grad()
def quantised_cp_batch(q, d):
    """Vectorised integer reference on decoded records (torch int64)."""
    w0 = torch.from_numpy(q.w0)
    b0, w1, b1 = torch.from_numpy(q.b0), torch.from_numpy(q.w1), torch.from_numpy(q.b1)
    H = q.hidden
    a = torch.clamp(b0 + w0[d["f_stm"]].sum(1), 0, QA)
    b = torch.clamp(b0 + w0[d["f_nstm"]].sum(1), 0, QA)
    W = w1[d["bucket"]]
    if q.activation == 2:  # pairwise: first half of the accumulator times the second half, one weight per product
        h = H // 2
        S = (a[:, :h] * a[:, h:] * W[:, :h]).sum(1) + (b[:, :h] * b[:, h:] * W[:, h:]).sum(1)
    else:
        S = (a * a * W[:, :H]).sum(1) + (b * b * W[:, H:]).sum(1)
    T = (S + b1[d["bucket"]]) * SCALE
    cp = torch.div(T.abs(), D, rounding_mode="floor") * torch.sign(T)
    return cp.clamp(-EVAL_LIMIT, EVAL_LIMIT)


@torch.no_grad()
def float_vs_quantised(net, q, val, limit=100000, batch=512, forward="net"):
    """|integer reference - float forward| in cp on validation records. forward: "net" = the net's own mode (QAT nets run on the
    export grids), "plain" = plain float weights (post-training-quantisation error), "grid" = export grids (fidelity of the export)."""
    qat = {"net": None, "plain": False, "grid": True}[forward]
    errs = []
    for s in range(0, min(val.shape[0], limit), batch):
        d = nt.decode(torch.from_numpy(val[s:min(s + batch, limit)]), net.arch, net.scheme, include_classical=False)
        fcp = (net(d["f_stm"], d["f_nstm"], d["bucket"], qat=qat).double() * SCALE).clamp(-EVAL_LIMIT, EVAL_LIMIT)
        errs.append((quantised_cp_batch(q, d).double() - fcp).abs())
    e = torch.cat(errs)
    return {"positions": int(e.numel()), "max_abs_cp": float(e.max()), "mean_abs_cp": float(e.mean()),
            "p99_abs_cp": float(torch.quantile(e, 0.99)), "forward": forward}


@torch.no_grad()
def score_mse(val, cp_fn, limit=1000000, batch=512, arch=1, scheme=0, include_classical=True):
    """Validation MSE of sigmoid(cp / SCALE) against sigmoid(score / SCALE) (the selection metric of docs/V0.5/N1-PLAN.md amendment 3);
    cp_fn maps a decoded batch to centipawns."""
    tot, n = 0.0, 0
    for s in range(0, min(val.shape[0], limit), batch):
        d = nt.decode(torch.from_numpy(val[s:min(s + batch, limit)]), arch, scheme, include_classical=include_classical)
        p = torch.sigmoid(cp_fn(d).double() / SCALE)
        t = torch.sigmoid(d["score"].double() / SCALE)
        tot += float(((p - t) ** 2).sum())
        n += p.numel()
    return tot / n


@torch.no_grad()
def fused_q3(net, q, val, *, error_limit=100000, mse_limit=1000000, batch=512):
    """Same rows, original batch boundaries, integer and float expressions.
    Share the common decoded batches and predictions without reducing coverage.
    The partial diagnostic boundary is decoded separately (original tensor shape).
    """
    if not (0 < error_limit <= mse_limit and batch>0 and len(val)>0):
        raise ValueError("invalid Q3 sample limits")
    error_n=min(len(val),error_limit)
    mse_n=min(len(val),mse_limit)
    residual=bool(net.residual)
    errors={"grid":[],"plain":[]}
    int_total=float_total=0.0
    for start in range(0,mse_n,batch):
        stop=min(start+batch,mse_n)
        d=nt.decode(torch.from_numpy(val[start:stop]),net.arch,net.scheme,include_classical=residual)
        integer=quantised_cp_batch(q,d).double()
        plain=net(d["f_stm"],d["f_nstm"],d["bucket"],qat=False).double()*SCALE
        resid=d["classical"].double() if residual else 0.0
        target=torch.sigmoid(d["score"].double()/SCALE)
        int_total+=float(((torch.sigmoid((integer+resid)/SCALE)-target)**2).sum())
        float_total+=float(((torch.sigmoid((plain+resid)/SCALE)-target)**2).sum())
        if start>=error_n:continue
        end=min(stop,error_n)
        if end!=stop:
            # Original float_vs_quantised() also uses a short final batch.
            d=nt.decode(torch.from_numpy(val[start:end]),net.arch,net.scheme,include_classical=False)
            integer=quantised_cp_batch(q,d).double()
            plain=net(d["f_stm"],d["f_nstm"],d["bucket"],qat=False).double()*SCALE
        grid=net(d["f_stm"],d["f_nstm"],d["bucket"],qat=True).double()*SCALE
        errors["grid"].append((integer-grid.clamp(-EVAL_LIMIT,EVAL_LIMIT)).abs())
        errors["plain"].append((integer-plain.clamp(-EVAL_LIMIT,EVAL_LIMIT)).abs())
    result={}
    for forward,key in (("grid","fidelity_export_grid"),("plain","float_vs_quantised_validation")):
        e=torch.cat(errors[forward])
        if e.numel()!=error_n:raise ValueError("Q3 diagnostic sample count mismatch")
        result[key]={"positions":int(e.numel()),"max_abs_cp":float(e.max()),
            "mean_abs_cp":float(e.mean()),"p99_abs_cp":float(torch.quantile(e,0.99)),"forward":forward}
    result["integer_val_score_mse"]=int_total/mse_n
    result["plain_float_val_score_mse"]=float_total/mse_n
    return result


def engine_eval(engine, net_path, fen):
    return engine_evals(engine, net_path, [fen])[0]


@torch.no_grad()
def engine_validation_sample(net, q, val, engine, path, count=1000):
    """Deterministic spread over held-out rows; exact integer parity + diagnostics."""
    if count < 1 or len(val) < 1:
        raise ValueError("nonempty engine audit required")
    indices = np.linspace(0, len(val)-1, min(count, len(val)), dtype=np.int64)
    rows = val[indices]
    fens = [record_fen(row) for row in rows]
    actual = np.asarray(engine_evals(engine, path, fens), dtype=np.int64)
    expected, floats = [], []
    clipped = low = high = activations = 0
    for start in range(0, len(rows), 256):
        d = nt.decode(torch.from_numpy(rows[start:start+256]), net.arch, net.scheme,
                      include_classical=False)
        f = (net(d["f_stm"], d["f_nstm"], d["bucket"], qat=False).double() * SCALE)
        floats.extend(f.numpy().tolist())
        expected.extend(quantised_cp_batch(q, d).numpy().tolist())
        for key in ("f_stm", "f_nstm"):
            acc = q.b0 + q.w0[d[key].numpy()].sum(axis=1)
            low += int((acc < 0).sum()); high += int((acc > QA).sum())
            activations += acc.size
    expected = np.asarray(expected, dtype=np.int64)
    floats = np.asarray(floats, dtype=np.float64)
    if not np.isfinite(floats).all():
        raise ValueError("nonfinite float evaluation")
    clipped = int((np.abs(floats) > EVAL_LIMIT).sum())
    floats = np.clip(floats, -EVAL_LIMIT, EVAL_LIMIT)
    delta = actual - floats
    mismatch = int((actual != expected).sum())
    report = {"positions": len(rows), "integer_mismatches": mismatch,
              "float_vs_cpp_rmse_cp": float(np.sqrt(np.mean(delta**2))),
              "float_vs_cpp_mae_cp": float(np.mean(np.abs(delta))),
              "float_vs_cpp_p99_cp": float(np.percentile(np.abs(delta), 99)),
              "float_vs_cpp_max_cp": float(np.max(np.abs(delta))),
              "float_vs_cpp_correlation": float(np.corrcoef(floats, actual)[0,1])
                  if np.std(floats)>0 and np.std(actual)>0 else None,
              "float_eval_clipped_fraction": clipped/len(rows),
              "accumulator_below_zero_fraction": low/activations,
              "accumulator_above_QA_fraction": high/activations}
    if mismatch:
        raise RuntimeError(f"held-out engine integer mismatch: {mismatch}/{len(rows)}")
    return report


def export(args):
    run = Path(args.run)
    cfg = json.loads((run / "config.json").read_text())
    state = torch.load(run / args.checkpoint, map_location="cpu", weights_only=True)
    sd = state["model"]
    a2 = cfg.get("arch") == "BT-A2"
    scheme = cfg.get("bucket_scheme", 0) if a2 else 0
    net = nt.BTNet(cfg["hidden"], cfg["seed"], qat=cfg.get("qat", False), residual=cfg.get("residual", False), arch=2 if a2 else 1, scheme=scheme,
                    activation=2 if cfg.get("activation") == "pairwise" else 1, factorize=bool(cfg.get("factorize")))
    resid = (lambda d: d["classical"].double()) if cfg.get("residual", False) else (lambda d: 0.0)  # hybrid: engine adds classical (EvalMode)
    net.load_state_dict(sd)
    sd = nt.fold_factor(sd)
    q = quantise({"ft.weight": sd["ft.weight"], "b0": sd["b0"], "w1": sd["w1"], "b1": sd["b1"]}, scheme=scheme)
    q.provenance = bytes.fromhex(cfg["pack_manifest_sha256"])
    digest = write_btnn(q, args.out)
    again = read_btnn(args.out)  # the written file must pass the independent Python loader
    assert np.array_equal(again.w0, q.w0) and np.array_equal(again.w1, q.w1)
    report = {"btnn": str(args.out), "file_sha256": hashlib.sha256(Path(args.out).read_bytes()).hexdigest(), "checksum": digest,
              "hidden": q.hidden, "trained_steps": state["step"], "pack_manifest_sha256": cfg["pack_manifest_sha256"],
              "arch": "BT-A2" if a2 else "BT-A1", "bucket_scheme": scheme, "activation": "pairwise" if q.activation == 2 else "screlu",
              "weight_ranges_q": {"l0w": [int(q.w0[:q.nf].min()), int(q.w0[:q.nf].max())], "l0b": [int(q.b0.min()), int(q.b0.max())],
                                  "l1w": [int(q.w1.min()), int(q.w1.max())], "l1b": [int(q.b1.min()), int(q.b1.max())]}}
    val = nt.load_split(args.pack, "validation")
    if nt.sha256_file(Path(args.pack) / "manifest.json") != cfg["pack_manifest_sha256"]:
        raise SystemExit("the pack differs from the one the run was trained on")
    # Q3 measurement contract v2 (docs/V0.5/Q3-CONTRACT.md): fidelity of the export, post-training-quantisation error, accuracy damage
    if getattr(args,"fused_q3",False):
        report.update(fused_q3(net,q,val))
    else:
        report["fidelity_export_grid"] = float_vs_quantised(net, q, val, forward="grid")
        report["float_vs_quantised_validation"] = float_vs_quantised(net, q, val, forward="plain")
        report["integer_val_score_mse"] = score_mse(val, lambda d: quantised_cp_batch(q, d).double() + resid(d), arch=net.arch, scheme=net.scheme, include_classical=bool(cfg.get("residual")))
        report["plain_float_val_score_mse"] = score_mse(val, lambda d: net(d["f_stm"], d["f_nstm"], d["bucket"], qat=False).double() * SCALE + resid(d), arch=net.arch, scheme=net.scheme, include_classical=bool(cfg.get("residual")))
    report["qat_run"] = bool(cfg.get("qat", False))
    report["residual_run"] = bool(cfg.get("residual", False))  # the *_val_score_mse values above then include the classical evaluation
    gates = {"Q3_FID_max_abs_cp_le_1.1": report["fidelity_export_grid"]["max_abs_cp"] <= 1.1}
    ptq = report["float_vs_quantised_validation"]
    gates["Q3_PTQ_mean_le_5_max_le_60 (binding only without QAT)"] = ptq["mean_abs_cp"] <= 5 and ptq["max_abs_cp"] <= 60
    if args.float_reference_mse is not None:
        report["float_reference_mse"] = args.float_reference_mse
        gates["Q3_DMG_integer_mse_le_1.05_x_float_reference"] = report["integer_val_score_mse"] <= 1.05 * args.float_reference_mse
    report["q3_gates"] = gates
    if args.engine:
        fens = [l.strip() for l in open(args.check_fens)] if args.check_fens else [
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", "6k1/5ppp/8/8/8/8/5PPP/3R2K1 b - - 0 1"]
        bad = [(f, ref_cp_fen(q, f), cp) for f, cp in zip(fens, engine_evals(args.engine, args.out, fens))]
        bad = [b for b in bad if b[1] != b[2]]
        report["engine_cross_check"] = {"positions": len(fens), "mismatches": len(bad)}
        if bad:
            raise SystemExit("engine and Python reference disagree: " + json.dumps(bad[:3]))
        report["heldout_engine_audit"] = engine_validation_sample(net, q, val, args.engine, args.out, getattr(args, "engine_samples", 1000))
    Path(args.report).write_text(json.dumps(report, indent=1, sort_keys=True))
    print(json.dumps(report, indent=1, sort_keys=True))
    mandatory = [gates["Q3_FID_max_abs_cp_le_1.1"]]
    if not report["qat_run"]:
        mandatory.append(gates["Q3_PTQ_mean_le_5_max_le_60 (binding only without QAT)"])
    if args.float_reference_mse is not None:
        mandatory.append(gates["Q3_DMG_integer_mse_le_1.05_x_float_reference"])
    if not all(mandatory):
        raise SystemExit("mandatory Q3 gate failed; do not promote")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", required=True, type=Path, help="trainer run directory")
    p.add_argument("--pack", required=True, type=Path, help="the pack the run was trained on (validation split is read)")
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--report", required=True, type=Path)
    p.add_argument("--engine", type=Path, help="Blackthink binary for the bit-exact cross-check")
    p.add_argument("--check-fens", type=Path)
    p.add_argument("--engine-samples", type=int, default=1000)
    p.add_argument("--fused-q3", action="store_true", help="experimental shared Q3 metric pass; identical sample limits")
    p.add_argument("--checkpoint", default="checkpoint.pt", help="file in the run directory (checkpoint.pt = final, best.pt = lowest validation loss)")
    p.add_argument("--float-reference-mse", type=float,
                   help="validation score MSE of the best plain-float (non-QAT) run on the same pack: enables the Q3-DMG gate")
    export(p.parse_args())


if __name__ == "__main__":
    main()

