#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
NET=../../gen17-recovery/gen13-c0.bnn
test "$(sha256sum "$NET"|cut -d' ' -f1)" = 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96
test "$(sha256sum openings.tsv|cut -d' ' -f1)" = c2d1a5157135477be06489c1503d29735ddab6952dca413bcc71bb5365de5ffc
for i in 0 1 2; do build/paired "worker-$i" 64 30000 300 openings.tsv "$NET" "$i" 3 >"worker-$i.log" 2>&1 & pids[$i]=$!;done
rc=0; for p in "${pids[@]}"; do wait "$p" || rc=1; done
if ((rc)); then echo 'MATCH FAILED';exit 1;fi
echo 'MATCH CHILDREN ALL EXIT 0'
