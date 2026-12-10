#!/bin/bash
# Auto-resume entry point (idempotent; run detached: (setsid nohup ./ensure_running.sh >> ensure.log 2>&1 &)).
# 1) restore state from the state branch if the local disk is behind, 2) refuse if a chain is alive (flock held AND pgrep sees it),
# 3) start the chain under the kernel lock /home/user/chain.lock, which is released automatically when the chain dies.
cd /home/user
if pgrep -f "verify_all.sh|master.sh|n4_chain.sh" > /dev/null && ! flock -n /home/user/chain.lock true; then echo "running"; exit 0; fi
grep -q "profile done" /home/user/n4profile.log 2>/dev/null && { echo finished; exit 0; }
/home/user/bt-n3-s5/tools/chain/state_restore.sh
exec setsid nohup flock -n /home/user/chain.lock ./verify_all.sh >> master.log 2>&1
