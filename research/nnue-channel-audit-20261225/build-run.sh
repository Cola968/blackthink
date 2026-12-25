#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
base=../../compute-coordinator-20261225/BT-C-001/base
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$base/src" activation.cpp "$base/build/libbt.a" -o activation
python audit.py
