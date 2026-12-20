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
import tempfile
import copy
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nnue_train as nt  # noqa: E402

HEADER = 128
QA, QB, SCALE, EVAL_LIMIT = nt.QA, nt.QB, nt.SCALE, 20000
D = QA * QA * QB
ACC_TERMS, L1_MAX = 40, 128


class QNet:
    """Quantised network as integer numpy arrays: w0 (768+1 pad row, H) int16, b0 (H), w1 (8, 2H), b1 (8) int32."""

    def __init__(self, w0, b0, w1, b1, provenance=b"\0" * 32, scheme=0, mirrored=False):
        self.nf = w0.shape[0]                                   # 768 (BT-A1) or 6144 (BT-A2, king buckets)
        if self.nf not in (nt.NUM_FEATURES, nt.NUM_FEATURES_KB):
            raise ValueError("unsupported feature count")
        self.arch = 2 if self.nf == nt.NUM_FEATURES_KB else 1
        self.scheme = scheme                                    # output-bucket scheme (A2 only; stored in the header flags)
        self.mirrored = mirrored                                # BT-A3 (N7-A): feature set 3 (horizontal king mirroring); same file size as A2
        self.w0 = np.zeros((self.nf + 1, w0.shape[1]), dtype=np.int64)
        self.w0[:self.nf] = w0
        self.b0, self.w1, self.b1 = b0.astype(np.int64), w1.astype(np.int64), b1.astype(np.int64)
        self.hidden = w0.shape[1]
        self.provenance = provenance

    def check_bounds(self):
        """Same conditions as the engine's loader (CONTRACT.md section 2). Raises ValueError."""
        H = self.hidden
        if H % 16 or not 16 <= H <= 1024:
            raise ValueError("hidden size must be a multiple of 16 in 16..1024")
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
    assert len(payload) == (2 * q.nf + 34) * q.hidden + 32
    h = bytearray(HEADER)
    a2 = q.arch == 2   # BT-A2: file version 2, arch 2, feature set 2, header flags = output-bucket scheme
    struct.pack_into("<4sIIIIIIIiiiIQ", h, 0, b"BTNN", 2 if a2 else 1, 2 if a2 else 1, (3 if getattr(q, "mirrored", False) else 2) if a2 else 1, q.nf, q.hidden, nt.BUCKETS, 1, QA, QB, SCALE,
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
    ok2 = (ver, arch, nfeat, nb, act, qa, qb, scale) == (2, 2, nt.NUM_FEATURES_KB, 8, 1, QA, QB, SCALE) and fset in (2, 3) and flags in (0, 1)
    if not (ok1 or ok2):
        raise ValueError("unsupported header")
    if H % 16 or not 16 <= H <= 1024 or plen != (2 * nfeat + 34) * H + 32 or len(data) != HEADER + plen or any(data[120:128]):
        raise ValueError("bad sizes")
    payload = data[HEADER:]
    if hashlib.sha256(data[0:56] + data[88:120] + payload).digest() != data[56:88]:
        raise ValueError("checksum mismatch")
    o = 0
    w0 = np.frombuffer(payload, "<i2", nfeat * H, o).reshape(nfeat, H); o += nfeat * H * 2
    b0 = np.frombuffer(payload, "<i2", H, o); o += H * 2
    w1 = np.frombuffer(payload, "<i2", nb * 2 * H, o).reshape(nb, 2 * H); o += nb * 2 * H * 2
    b1 = np.frombuffer(payload, "<i4", nb, o)
    q = QNet(w0, b0, w1, b1, bytes(data[88:120]), scheme=flags if ver == 2 else 0, mirrored=(ver == 2 and fset == 3))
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
        d = nt.decode(torch.from_numpy(np.frombuffer(rec, dtype=np.uint8).copy().reshape(1, 32)), 3 if getattr(q, "mirrored", False) else 2, q.scheme, need_classical=False)
        return int(quantised_cp_batch(q, d)[0])
    from nnue_features import encode_fen
    f_stm, f_nstm = encode_fen(fen)
    n = len(chess.Board(fen).piece_map())
    return ref_cp(q, f_stm, f_nstm, min(7, max(0, (n - 2) // 4)))


@torch.no_grad()
def quantised_cp_batch(q, d):
    """Vectorised integer reference on decoded records (torch int64)."""
    # Bound int64 gather buffers for wide models; preserve row order and exact integer arithmetic.
    rows = max(1, (128 * 1024 * 1024) // (d["f_stm"].shape[1] * q.hidden * 8))
    if d["bucket"].numel() > rows:
        return torch.cat([quantised_cp_batch(q, {k: d[k][i:i+rows]
                     for k in ("f_stm", "f_nstm", "bucket")})
                     for i in range(0, d["bucket"].numel(), rows)])
    w0 = torch.from_numpy(q.w0)
    b0, w1, b1 = torch.from_numpy(q.b0), torch.from_numpy(q.w1), torch.from_numpy(q.b1)
    H = q.hidden
    a = torch.clamp(b0 + w0[d["f_stm"]].sum(1), 0, QA)
    b = torch.clamp(b0 + w0[d["f_nstm"]].sum(1), 0, QA)
    W = w1[d["bucket"]]
    S = (a * a * W[:, :H]).sum(1) + (b * b * W[:, H:]).sum(1)
    T = (S + b1[d["bucket"]]) * SCALE
    cp = torch.div(T.abs(), D, rounding_mode="floor") * torch.sign(T)
    return cp.clamp(-EVAL_LIMIT, EVAL_LIMIT)


@torch.no_grad()
def float_vs_quantised(net, q, val, limit=100000, batch=20000, forward="net"):
    """|integer reference - float forward| in cp on validation records. forward: "net" = the net's own mode (QAT nets run on the
    export grids), "plain" = plain float weights (post-training-quantisation error), "grid" = export grids (fidelity of the export)."""
    qat = {"net": None, "plain": False, "grid": True}[forward]
    errs = []
    for s in range(0, min(val.shape[0], limit), batch):
        d = nt.decode(torch.from_numpy(val[s:s + batch]), net.arch, net.scheme)
        fcp = (net(d["f_stm"], d["f_nstm"], d["bucket"], qat=qat).double() * SCALE).clamp(-EVAL_LIMIT, EVAL_LIMIT)
        errs.append((quantised_cp_batch(q, d).double() - fcp).abs())
    e = torch.cat(errs)
    return {"positions": int(e.numel()), "max_abs_cp": float(e.max()), "mean_abs_cp": float(e.mean()),
            "p99_abs_cp": float(torch.quantile(e, 0.99)), "forward": forward}


@torch.no_grad()
def score_mse(val, cp_fn, limit=1000000, batch=20000, arch=1, scheme=0):
    """Validation MSE of sigmoid(cp / SCALE) against sigmoid(score / SCALE) (the selection metric of docs/V0.5/N1-PLAN.md amendment 3);
    cp_fn maps a decoded batch to centipawns."""
    tot, n = 0.0, 0
    for s in range(0, min(val.shape[0], limit), batch):
        d = nt.decode(torch.from_numpy(val[s:s + batch]), arch, scheme)
        p = torch.sigmoid(cp_fn(d).double() / SCALE)
        t = torch.sigmoid(d["score"].double() / SCALE)
        tot += float(((p - t) ** 2).sum())
        n += p.numel()
    return tot / n


@torch.no_grad()
def export_metrics_single_pass(net, q, val, fidelity_limit=100000, mse_limit=1000000, batch=20000):
    """Reuse decoded records, plain forward and integer evaluation across Q3 metrics.
    Retains the old batch boundaries, prefix lengths, rounding and reduction order.
    Defaults are multiples of batch; other positive limits use exact prefixes.
    """
    if not (batch > 0 and 0 < fidelity_limit <= mse_limit and len(val) > 0):
        raise ValueError("invalid validation limits")
    fidelity_n, mse_n = min(len(val), fidelity_limit), min(len(val), mse_limit)
    grid = net.grid_params()
    errors_grid, errors_plain = [], []
    int_total = plain_total = 0.0
    for s in range(0, mse_n, batch):
        d = nt.decode(torch.from_numpy(val[s:min(s+batch,mse_n)]), net.arch, net.scheme,
                      need_classical=net.residual)
        raw_int = quantised_cp_batch(q, d).double()
        raw_plain = net(d["f_stm"], d["f_nstm"], d["bucket"], qat=False).double() * SCALE
        if s < fidelity_n:
            k = min(raw_int.numel(), fidelity_n-s)
            fcp = (net(d["f_stm"][:k], d["f_nstm"][:k], d["bucket"][:k],
                       qat=True, grid=grid).double() * SCALE).clamp(-EVAL_LIMIT, EVAL_LIMIT)
            errors_grid.append((raw_int[:k] - fcp).abs())
            errors_plain.append((raw_int[:k] - raw_plain[:k].clamp(-EVAL_LIMIT,EVAL_LIMIT)).abs())
        resid = d["classical"].double() if net.residual else 0.0
        target = torch.sigmoid(d["score"].double() / SCALE)
        int_total += float(((torch.sigmoid((raw_int+resid)/SCALE)-target)**2).sum())
        plain_total += float(((torch.sigmoid((raw_plain+resid)/SCALE)-target)**2).sum())
    def summary(chunks, name):
        e = torch.cat(chunks)
        return {"positions":int(e.numel()), "max_abs_cp":float(e.max()), "mean_abs_cp":float(e.mean()),
                "p99_abs_cp":float(torch.quantile(e,0.99)), "forward":name}
    return {"fidelity_export_grid":summary(errors_grid,"grid"),
            "float_vs_quantised_validation":summary(errors_plain,"plain"),
            "integer_val_score_mse":int_total/mse_n, "plain_float_val_score_mse":plain_total/mse_n}


def engine_eval(engine, net_path, fen):
    """cp reported by the C++ engine (`eval` with EvalFile set), side to move's point of view."""
    cmds = f"setoption name EvalFile value {net_path}\nposition fen {fen}\neval\nquit\n"
    out = subprocess.run([str(engine)], input=cmds, capture_output=True, text=True, timeout=60).stdout
    for line in out.splitlines():
        if line.startswith("info string eval ") and "NNUE" in line:
            return int(line.split()[3])
    raise RuntimeError("engine did not report an NNUE eval:\n" + out)


def _export(args):
    run = Path(args.run)
    cfg = json.loads((run / "config.json").read_text())
    state = torch.load(run / args.checkpoint, map_location="cpu", weights_only=True)
    sd = state["model"]
    a3 = cfg.get("arch") == "BT-A3"
    a2 = cfg.get("arch") in ("BT-A2", "BT-A3")
    scheme = cfg.get("bucket_scheme", 0) if a2 else 0
    net = nt.BTNet(cfg["hidden"], cfg["seed"], qat=cfg.get("qat", False), residual=cfg.get("residual", False), arch=3 if a3 else (2 if a2 else 1), scheme=scheme)
    net.load_state_dict(sd)
    q = quantise({"ft.weight": sd["ft.weight"], "b0": sd["b0"], "w1": sd["w1"], "b1": sd["b1"]}, scheme=scheme)
    q.mirrored = a3
    q.provenance = bytes.fromhex(cfg["pack_manifest_sha256"])
    digest = write_btnn(q, args.out)
    again = read_btnn(args.out)  # the written file must pass the independent Python loader
    assert np.array_equal(again.w0, q.w0) and np.array_equal(again.w1, q.w1)
    report = {"btnn": str(args.out), "file_sha256": hashlib.sha256(Path(args.out).read_bytes()).hexdigest(), "checksum": digest,
              "hidden": q.hidden, "trained_steps": state["step"], "pack_manifest_sha256": cfg["pack_manifest_sha256"],
              "arch": "BT-A3" if a3 else ("BT-A2" if a2 else "BT-A1"), "bucket_scheme": scheme,
              "weight_ranges_q": {"l0w": [int(q.w0[:q.nf].min()), int(q.w0[:q.nf].max())], "l0b": [int(q.b0.min()), int(q.b0.max())],
                                  "l1w": [int(q.w1.min()), int(q.w1.max())], "l1b": [int(q.b1.min()), int(q.b1.max())]}}
    val = nt.load_split(args.pack, "validation")
    if nt.sha256_file(Path(args.pack) / "manifest.json") != cfg["pack_manifest_sha256"]:
        raise SystemExit("the pack differs from the one the run was trained on")
    # Q3 measurement contract v2 (docs/V0.5/Q3-CONTRACT.md): fidelity of the export, post-training-quantisation error, accuracy damage
    if getattr(args, "fast_validation", False):
        report.update(export_metrics_single_pass(net,q,val))
    else:
        resid = (lambda d: d["classical"].double()) if net.residual else (lambda d:0.0)
        report["fidelity_export_grid"] = float_vs_quantised(net,q,val,forward="grid")
        report["float_vs_quantised_validation"] = float_vs_quantised(net,q,val,forward="plain")
        report["integer_val_score_mse"] = score_mse(val,lambda d:quantised_cp_batch(q,d).double()+resid(d),arch=net.arch,scheme=net.scheme)
        report["plain_float_val_score_mse"] = score_mse(val,lambda d:net(d["f_stm"],d["f_nstm"],d["bucket"],qat=False).double()*SCALE+resid(d),arch=net.arch,scheme=net.scheme)
    report["fast_validation"] = bool(getattr(args,"fast_validation",False))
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
        bad = [(f, ref_cp_fen(q, f), engine_eval(args.engine, args.out, f)) for f in fens]
        bad = [b for b in bad if b[1] != b[2]]
        report["engine_cross_check"] = {"positions": len(fens), "mismatches": len(bad)}
        if bad:
            raise SystemExit("engine and Python reference disagree: " + json.dumps(bad[:3]))
    Path(args.report).write_text(json.dumps(report, indent=1, sort_keys=True))
    print(json.dumps(report, indent=1, sort_keys=True))


def export(args):
    """Guarded runs may publish an export only from an approved best checkpoint.
    Run existing Q3 export into quarantine, then independently check integer scores on validation.
    Existing unguarded export behavior is unchanged.
    """
    cfg = json.loads((Path(args.run) / "config.json").read_text())
    if not cfg.get("freeze_teacher_hidden"):
        return _export(args)
    if cfg.get("teacher_guard_version") != 1 or args.checkpoint != "best.pt" or not args.teacher_bnn:
        raise SystemExit("guarded export requires --checkpoint best.pt --teacher-bnn EXACT_TEACHER")
    if nt.sha256_file(args.teacher_bnn) != cfg["teacher_bnn_sha256"]:
        raise SystemExit("teacher identity mismatch")
    state = torch.load(Path(args.run) / "best.pt", map_location="cpu", weights_only=True)
    if state.get("config") != cfg or not state.get("teacher_guard", {}).get("pass_guard"):
        raise SystemExit("best.pt is not a matching guarded checkpoint")
    del state
    if args.out.exists() or args.report.exists():
        raise SystemExit("guarded output/report must be new paths")
    if nt.sha256_file(Path(args.pack) / "manifest.json") != cfg["pack_manifest_sha256"]:
        raise SystemExit("wrong pack")
    from n6_teacher_guard import exported_gate
    with tempfile.TemporaryDirectory(prefix="n6-export-quarantine-", dir=args.out.parent) as tmp:
        a = copy.copy(args)
        a.out, a.report = Path(tmp)/"candidate.bnn", Path(tmp)/"report.json"
        _export(a)
        report = json.loads(a.report.read_text())
        guard = exported_gate(args.teacher_bnn, a.out, args.pack, 4096, 20261215,
                              cfg["lambda"], cfg["teacher_drift_cp"], cfg["teacher_max_drift_cp"])
        q3 = report["q3_gates"]
        passed = (guard["pass_guard"] and q3["Q3_FID_max_abs_cp_le_1.1"] and
                  q3.get("Q3_DMG_integer_mse_le_1.05_x_float_reference", True))
        report.update(btnn=str(args.out) if passed else None, integer_teacher_guard=guard,
                      guarded_export_pass=bool(passed), release_approved=False)
        # No fallback masquerading as a new candidate. Rejected bytes stay in quarantine.
        if passed:
            with args.out.open("xb") as f:f.write(a.out.read_bytes())
        with args.report.open("x") as f:json.dump(report,f,indent=2);f.write("\n")
        if not passed:
            raise SystemExit("guarded export rejected; retain exact teacher BNN")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", required=True, type=Path, help="trainer run directory")
    p.add_argument("--pack", required=True, type=Path, help="the pack the run was trained on (validation split is read)")
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--report", required=True, type=Path)
    p.add_argument("--engine", type=Path, help="Blackthink binary for the bit-exact cross-check")
    p.add_argument("--check-fens", type=Path)
    p.add_argument("--checkpoint", default="checkpoint.pt", help="file in the run directory (checkpoint.pt = final, best.pt = lowest validation loss)")
    p.add_argument("--teacher-bnn", type=Path, help="exact teacher required for guarded residual export")
    p.add_argument("--fast-validation", action="store_true", help="reuse Q3 validation work; run fast trainer parity test first")
    p.add_argument("--float-reference-mse", type=float,
                   help="validation score MSE of the best plain-float (non-QAT) run on the same pack: enables the Q3-DMG gate")
    export(p.parse_args())


if __name__ == "__main__":
    main()


