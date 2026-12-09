#!/bin/bash
# Run the official EAS tool V6.0 (Windows batch, via wine) on Codex' N3-vs-N2 PGNs. Restart-safe: finished sets are skipped. Log: /home/user/eas-work/eas.log
W=/home/user/eas-work
T=/home/user/eas-tool/x/Engines_Aggressiveness_Statistics_tool_V6.0
export WINEDEBUG=-all WINEPREFIX=/home/user/eas-work/prefix
log() { echo "$(date -u +%T) $*" >> $W/eas.log; }
until grep -q '^EXIT=' /home/user/eas-tool/apt.log; do sleep 15; done
grep -q '^EXIT=0' /home/user/eas-tool/apt.log || { log "wine install failed"; exit 1; }
log "wine ready: $(wine --version 2>&1 | head -1)"
for name in n3-vs-n2-5000nodes n3-vs-n2-2000nodes n3-vs-n2-3plus003; do
  [ -f $W/out/$name.txt ] && { log "skip $name"; continue; }
  mkdir -p $W/out $W/run-$name
  rm -rf $W/run-$name/*; cp -r "$T"/* $W/run-$name/; cp $W/$name.pgn $W/run-$name/
  ( cd $W/run-$name && echo "$name" | timeout 1200 xvfb-run -a wine cmd /c EAS_Tool_V6.0.bat > $W/out/$name.console.txt 2>&1 )
  log "$name rc=$?"
  cat $W/run-$name/bin/statistics_EAS_rating*.txt $W/run-$name/bin/eas_singlestat_out.txt > $W/out/$name.txt 2>/dev/null || ls $W/run-$name/bin >> $W/eas.log
done
log "done"
