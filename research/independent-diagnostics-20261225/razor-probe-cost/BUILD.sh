#!/bin/bash
set -euo pipefail
# From existing local diagnostic directory; reference exact C001 source and lib.
base=../../compute-coordinator-20261225/BT-C-001/base
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$base/src" -c search.cpp -o search.o
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$base/src" driver.cpp search.o "$base/build/libbt.a" -o probe-driver
python count.py
