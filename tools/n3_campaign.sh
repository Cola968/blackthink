#!/bin/bash
# N3 research-kit campaign: smoke -> BadCapLMR (2 disjoint opening ranges) -> root ordering -> EAS (official V6 via wine). Restart-safe (markers). Log: $L
K=/home/user/bt-kit/experiments/n3-kit; ST=/home/user/nnue-data/campaign.state; L=/home/user/nnue-data/campaign.log
PY=/home/user/venv-nnue/bin/python; W=/home/user/eas-work; T=/home/user/eas-tool/x/Engines_Aggressiveness_Statistics_tool_V6.0
export BT_NET=/home/user/n3net/n3-best-verified.bnn BT_NET_SHA256=ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e BT_WORKERS=3
export WINEDEBUG=-all WINEPREFIX=$W/prefix
mkdir -p $ST; log(){ echo "$(date -u +%T) $*" >> $L; }
[ "$(sha256sum $BT_NET | cut -d' ' -f1)" = "$BT_NET_SHA256" ] || { log "N3 hash mismatch"; exit 1; }
cd $K
step(){ n=$1; shift; [ -f $ST/$n ] && return 0; log "BEGIN $n"; "$@" >> $L 2>&1; rc=$?; log "END $n rc=$rc"; [ $rc -eq 0 ] && touch $ST/$n; return 0; }
[ -d v15order ] || step prep15 bash prepare.sh v15order
step smoke env V15_BINARY=v15order/blackthink V15_EXTRA='{"order":{"AttackOrder":1}}' python3 match_v15.py n3-smoke-order nodes 10000 100 1 order
step badcapA env V16_BINARY=v16search/blackthink V16_EXTRA='{"badlmr":{"BadCapLMR":1}}' python3 match_v16.py n3-badcap-clock clock 3000 1200 40 badlmr
step badcapB env V16_BINARY=v16search/blackthink V16_EXTRA='{"badlmr":{"BadCapLMR":1}}' python3 match_v16.py n3-badcap-clock-b clock 3000 1300 80 badlmr
step order env V15_BINARY=v15order/blackthink V15_EXTRA='{"order":{"AttackOrder":1}}' python3 match_v15.py n3-order-clock clock 3000 1000 40 order
step sum15 python3 summarize_v15.py
step sum16 python3 summarize_v16.py
# EAS on the finished completed-game PGNs (separate files; timed sets only)
eas(){ name=$1; [ -f $W/out/$name.txt ] && return 0; mkdir -p $W/out; rm -rf $W/run-$name; mkdir -p $W/run-$name; cp -r "$T"/* $W/run-$name/; cp $W/$name.pgn $W/run-$name/
  ( cd $W/run-$name && echo "$name" | timeout 1500 xvfb-run -a /usr/lib/wine/wine64 cmd /c EAS_Tool_V6.0.bat > $W/out/$name.console.txt 2>&1 ); log "eas $name rc=$?"
  cat $W/run-$name/bin/statistics_EAS_rating*.txt $W/run-$name/bin/eas_singlestat_out.txt > $W/out/$name.txt 2>/dev/null; }
for j in $(ls $K/*n3-badcap-clock*.json $K/*n3-order-clock*.json 2>/dev/null); do n=$(basename $j .json); python3 $K/export_eas_pgn.py $j > $W/$n.pgn 2>>$L; done
for n in n3-vs-n2-3plus003 n3-vs-n2-5000nodes $(ls $W/*n3-*clock*.pgn 2>/dev/null | xargs -n1 basename | sed 's/\.pgn$//'); do eas $n; done
log "campaign done"
