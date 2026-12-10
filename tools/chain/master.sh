#!/bin/bash
# restart-safe master (2026-12-10, owner order): quiet NPS (done-marked), priority SPRTs with immediate publishing, then SMP, and the profile LAST (it was repeatedly cut by VM recycles).
grep -q '^bench chain done' /home/user/n4bench.log 2>/dev/null || /home/user/n4_rest.sh
/home/user/nps_idle.sh
/home/user/p1_chain.sh
/home/user/smp_test.sh
/home/user/n4_profile.sh
