#!/bin/bash
# restart-safe master (2026-12-10 evening): quiet N4 NPS/parity, finish the active N3 Futility replication, then the N4 reference campaign; SMP and profile last.
grep -q '^bench chain done' /home/user/n4bench.log 2>/dev/null || /home/user/n4_rest.sh
/home/user/nps_idle.sh
/home/user/nps_idle_n4.sh
/home/user/p1_chain.sh
/home/user/n4_chain.sh
/home/user/smp_test.sh
/home/user/n4_profile.sh
