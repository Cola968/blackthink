#!/usr/bin/env python3
"""Affine change of a net's evaluation through the output layer only: cp' = K*cp + OFFSET. usage: scale_net.py IN.bnn OUT.bnn K [OFFSET_CP]  (RESEARCH_ONLY)"""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nnue_export as E  # noqa: E402
q = E.read_btnn(sys.argv[1]); k = float(sys.argv[3]); off = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
q.w1 = np.rint(np.asarray(q.w1, np.float64) * k).astype(q.w1.dtype); q.b1 = np.rint(np.asarray(q.b1, np.float64) * k + off * E.D / E.SCALE).astype(q.b1.dtype)
q.check_bounds(); print(sys.argv[2], E.write_btnn(q, sys.argv[2])[:16])
