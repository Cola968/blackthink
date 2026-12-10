#!/bin/bash
# Restart-safe experiment chain; every stage skips itself when finished.
grep -q "speed sprt done" /home/user/speed.log 2>/dev/null || /home/user/speed_sprt.sh
grep -q "speed2 sprt done" /home/user/speed.log 2>/dev/null || /home/user/speed2.sh
grep -q "speed3 sprt done" /home/user/speed.log 2>/dev/null || /home/user/speed3.sh
grep -q "label noise done" /home/user/label_noise.log 2>/dev/null || /home/user/label_noise_run.sh
grep -q "verify_s5 done" /home/user/verify_s5.log 2>/dev/null || /home/user/verify_s5.sh
grep -q "verify2 done" /home/user/n4verify2.log 2>/dev/null || /home/user/n4_verify2.sh
grep -q "prof_search2 done" /home/user/prof_search2.log 2>/dev/null || /home/user/prof_search.sh
/home/user/master.sh
