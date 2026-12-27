#!/usr/bin/env python3
"""Read-only float-master/quantized movement diagnostic for BT-A1/A2/A3.

Inputs: two trusted local PyTorch checkpoints from the same architecture and
training recipe (e.g. exact warmstart and one milestone). No training, network
export, file write, or Elo estimate. torch is only needed for loading .pt.
The diagnostics use the float64 ties-to-even rounding in nnue_export.quantise.
Virtual features are refused: their folded state must be handled separately.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

QA, QB = 255, 64
SCALES = {"ft.weight": QA, "b0": QA, "w1": QB, "b1": QA * QA * QB}
ARCH_FEATURES = {"BT-A1": 768, "BT-A2": 6144, "BT-A3": 6144}
CONFIG_KEYS = ("arch", "hidden", "qat", "bucket_scheme", "residual", "virtual_features")


def sha256(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def validate_config(base, candidate):
    for cfg in (base, candidate):
        if cfg.get("arch") not in ARCH_FEATURES or type(cfg.get("hidden")) is not int:
            raise ValueError("missing or unsupported architecture metadata")
        if not 16 <= cfg["hidden"] <= 1024 or cfg["hidden"] % 16:
            raise ValueError("invalid hidden width")
        if cfg.get("qat") is not True:
            raise ValueError("this diagnostic requires QAT checkpoints")
        if cfg.get("virtual_features", False):
            raise ValueError("virtual features need an explicit folded comparison")
    defaults = {"bucket_scheme": 0, "residual": False, "virtual_features": False}
    for key in CONFIG_KEYS:
        if base.get(key, defaults.get(key)) != candidate.get(key, defaults.get(key)):
            raise ValueError(f"incompatible configuration: {key}")


def arrays(model, cfg):
    if set(model) != set(SCALES):
        raise ValueError("unsupported model tensor set (including virtual features)")
    H = cfg["hidden"]
    nf = ARCH_FEATURES[cfg["arch"]]
    shapes = {"ft.weight": (nf + 1, H), "b0": (H,), "w1": (8, 2 * H), "b1": (8,)}
    decoded = {}
    for name, shape in shapes.items():
        original = np.asarray(model[name])
        if not np.issubdtype(original.dtype, np.floating):
            raise ValueError(f"expected original float tensor: {name}")
        a = original.astype(np.float64, copy=False)
        if a.shape != shape or not np.isfinite(a).all():
            raise ValueError(f"wrong shape or nonfinite value: {name}")
        if name == "ft.weight":
            if np.any(a[-1]):
                raise ValueError("nonzero padding row; exporter omits it")
            a = a[:-1]  # engine never loads trainer padding
        decoded[name] = a
    return decoded


def stats(a, b, scale):
    x, y = a * scale, b * scale
    q0, q1 = np.rint(x), np.rint(y)
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("nonfinite grid coordinates")
    drift = np.abs(y - x)
    unchanged = q0 == q1
    # Distance of the candidate master to its nearest quantization boundary.
    remaining = np.maximum(0, .5 - np.abs(y - q1))
    # Half-grid ties are not equivalent to crossing: q0/q1 already encode parity.
    inside = unchanged & (drift > 0)
    return {
        "elements": int(x.size),
        "float_changed": int(np.count_nonzero(drift)),
        "integer_changed": int(np.count_nonzero(~unchanged)),
        "integer_changed_fraction": float(np.mean(~unchanged)),
        "unchanged_integer_but_float_moved": int(np.count_nonzero(inside)),
        "unchanged_integer_moved_at_least_quarter_grid": int(np.count_nonzero(unchanged & (drift >= .25))),
        "mean_abs_float_drift_in_grid_units": float(drift.mean()),
        "p95_abs_float_drift_in_grid_units": float(np.quantile(drift, .95)),
        "max_abs_float_drift_in_grid_units": float(drift.max()),
        "max_abs_integer_delta": float(np.max(np.abs(q1 - q0))),
        "unchanged_integer_near_boundary_within_0_1_grid": int(np.count_nonzero(inside & (remaining <= .1))),
    }


def compare(base, candidate, base_cfg, candidate_cfg):
    validate_config(base_cfg, candidate_cfg)
    a, b = arrays(base, base_cfg), arrays(candidate, candidate_cfg)
    result = {}
    for name, scale in SCALES.items():
        m = stats(a[name], b[name], scale)
        if name == "w1":
            m["output_buckets"] = [stats(x, y, scale) for x, y in zip(a[name], b[name])]
        if name == "ft.weight" and base_cfg["arch"] != "BT-A1":
            m["king_buckets"] = [stats(a[name][i:i+768], b[name][i:i+768], scale)
                                 for i in range(0, 6144, 768)]
        result[name] = m
    return {
        "technical_only": True, "architecture": base_cfg["arch"],
        "hidden": base_cfg["hidden"], "scales": SCALES, "tensors": result,
        "all_export_grid_values_unchanged": all(m["integer_changed"] == 0 for m in result.values()),
        "warning": "Not loader-bound validation, actual export verification, quality admission, or Elo evidence. Compare actual BNN payloads separately."
    }


def load_checkpoint(path):
    import torch  # deliberate optional import; safe weights-only loader
    ck = torch.load(path, map_location="cpu", weights_only=True)
    if not all(isinstance(v, torch.Tensor) and v.is_floating_point() for v in ck["model"].values()):
        raise ValueError("checkpoint contains non-floating parameters")
    model = {k: v.detach().cpu().double().numpy() for k, v in ck["model"].items()}
    return model, ck["config"], ck.get("step")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--base-sha256", required=True, help="known SHA-256 of exact start checkpoint")
    p.add_argument("--candidate-sha256", required=True, help="known SHA-256 of exact candidate checkpoint")
    args = p.parse_args()
    base_sha = sha256(args.base)
    candidate_sha = sha256(args.candidate)
    if base_sha != args.base_sha256.lower():
        p.error("base checkpoint SHA-256 mismatch")
    if candidate_sha != args.candidate_sha256.lower():
        p.error("candidate checkpoint SHA-256 mismatch")
    a, ac, astep = load_checkpoint(args.base)
    b, bc, bstep = load_checkpoint(args.candidate)
    if sha256(args.base) != base_sha or sha256(args.candidate) != candidate_sha:
        p.error("checkpoint changed during read")
    if type(astep) is int and type(bstep) is int and bstep < astep:
        p.error("candidate precedes base step; verify checkpoints")
    report = compare(a, b, ac, bc)
    report.update(base_sha256=base_sha, candidate_sha256=candidate_sha,
                  base_step=astep, candidate_step=bstep)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
