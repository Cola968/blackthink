#!/bin/bash
# Idempotent: (re)starts the experiment chain if it is not running and not finished.
if ps -eo stat,args | grep -E "verify_all.sh|master.sh|speed_sprt.sh|strength[23].sh" | grep -v grep | grep -qv '^Z'; then echo running; exit 0; fi
grep -q "profile done" /home/user/n4profile.log 2>/dev/null && { echo finished; exit 0; }
cd /home/user && setsid nohup ./verify_all.sh >> master.log 2>&1 &
echo restarted
