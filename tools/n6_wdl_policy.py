"""Objective selection for the guarded N6 residual. Legacy unguarded runs are unchanged."""
import math


def resolve_wdl_lambda(requested, guarded):
    # Guarded residual now defaults to pure search-score supervision.
    # An explicit .25 remains available for a matched research control.
    lam = (0.0 if guarded else 0.25) if requested is None else float(requested)
    if not math.isfinite(lam) or not 0.0 <= lam <= 1.0:
        raise ValueError("WDL lambda must be finite and in [0, 1]")
    return lam
