#!/bin/bash
# restart-safe master. Order (changed 2026-12-10): quiet-machine measurements first (idle NPS, profile), then the SPRT chains, then SMP strength. Each stage is idempotent / restart-safe.
grep -q '^bench chain done' /home/user/n4bench.log 2>/dev/null || /home/user/n4_rest.sh
/home/user/nps_idle.sh
/home/user/n4_profile.sh
/home/user/strength2.sh
/home/user/strength3.sh
/home/user/smp_test.sh
