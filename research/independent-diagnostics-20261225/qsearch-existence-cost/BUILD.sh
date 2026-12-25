#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
b=../../compute-coordinator-20261225/BT-C-001/base
flags=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$b/src")
g++ "${flags[@]}" -c search.cpp -o search.o
g++ "${flags[@]}" driver.cpp search.o "$b/build/libbt.a" -o probe-driver
python count.py
