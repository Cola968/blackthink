#!/bin/bash
# One command on any fresh Linux machine: checks files, builds, short self test, then the benchmark. start.sh NET_PRICE_PER_HOUR MAX_MINUTES
# The machine switches itself off after MAX_MINUTES. That does NOT end the bill everywhere (Verda charges stopped machines): delete machine AND volume in the provider's console.
set -e; cd "$(dirname "$0")"; PRICE=$1; MAX=$2; [ -n "$MAX" ] || { echo "usage: start.sh PRICE MAX_MINUTES"; exit 1; }
sudo -n shutdown -h +$MAX 2>/dev/null || shutdown -h +$MAX 2>/dev/null || echo "WARNING: no automatic shutdown possible here"
sha256sum -c SHA256SUMS
[ -x gen ] || command -v g++ >/dev/null || command -v clang++ >/dev/null || { sudo apt-get update -qq; sudo apt-get install -y -qq g++ python3; }
[ -x gen ] || bash build.sh "$PWD/src-tree" "$PWD/gen" x86-64-v3;   # normally the ready static program is sent, not the source
 ulimit -s 65536 || true; export LC_ALL=C
python3 bench.py --exe "$PWD/gen" --net net.bnn --exclude exclude.hex --starts starts.btd --out result --price "$PRICE" --minutes 4 --max-minutes 50 2>&1 | tee bench.log
