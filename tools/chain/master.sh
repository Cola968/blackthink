#!/bin/bash
# restart-safe master. Order (2026-12-10, owner request): quiet-machine measurements, Futility replication, priority-1 single SPRTs on the speed build, then the remaining groups.
grep -q '^bench chain done' /home/user/n4bench.log 2>/dev/null || /home/user/n4_rest.sh
/home/user/nps_idle.sh
/home/user/n4_profile.sh
/home/user/confirm.sh
/home/user/priority1.sh
/home/user/strength2.sh
/home/user/strength3.sh
/home/user/smp_test.sh
