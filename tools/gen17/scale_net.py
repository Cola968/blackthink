#!/usr/bin/env python3
"""Multiply a net's evaluation by K (output layer only), nothing else: to test whether a strength change is just a change of scale.
usage: scale_net.py IN.bnn OUT.bnn K  (RESEARCH_ONLY)"""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nnue_export as E  # noqa: E402
q = E.read_btnn(sys.argv[1]); k = float(sys.argv[3])
q.w1 = np.rint(np.asarray(q.w1, np.float64) * k).astype(q.w1.dtype); q.b1 = np.rint(np.asarray(q.b1, np.float64) * k).astype(q.b1.dtype)
q.check_bounds(); print(sys.argv[2], E.write_btnn(q, sys.argv[2])[:16])
