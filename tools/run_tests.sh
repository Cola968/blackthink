#!/usr/bin/env bash
# Builds Blackthink (Release + sanitizers) and runs all unit tests and the bench,
# writing logs to the directory given as $1 (default: docs/test-logs/latest).
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=${1:-docs/test-logs/latest}
mkdir -p "$OUT"
{
  echo "date:     $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "commit:   $(git rev-parse --short HEAD) ($(git rev-parse --abbrev-ref HEAD))$(git diff --quiet || echo ' + uncommitted changes')"
  echo "compiler: $(c++ --version | head -1)"
  echo "cmake:    $(cmake --version | head -1)"
  echo "cpu:      $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2- | sed 's/^ //') ($(nproc) threads)"
  echo "os:       $(uname -sr)"
} > "$OUT/environment.txt"

cmake -S . -B build -DCMAKE_BUILD_TYPE=Release > /dev/null
cmake --build build -j"${JOBS:-$(nproc)}" > "$OUT/build_release.txt" 2>&1
(cd build && ctest --output-on-failure -V) > "$OUT/ctest_release.txt" 2>&1

cmake -S . -B build-asan -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_FLAGS="-fsanitize=address,undefined -fno-sanitize-recover=all" > /dev/null
cmake --build build-asan -j"${JOBS:-$(nproc)}" > /dev/null 2>&1
(cd build-asan && ctest --output-on-failure) > "$OUT/ctest_asan_ubsan.txt" 2>&1

cmake -S . -B build-tsan -DCMAKE_BUILD_TYPE=RelWithDebInfo -DCMAKE_CXX_FLAGS="-fsanitize=thread" > /dev/null
cmake --build build-tsan -j"${JOBS:-$(nproc)}" > /dev/null 2>&1
TSAN_OPTIONS=halt_on_error=1 ./build-tsan/test_uci > "$OUT/test_uci_tsan.txt" 2>&1

./build/blackthink bench 5 > "$OUT/bench_depth5.txt"
echo "all test logs written to $OUT"
