#!/bin/bash
cd /home/user/bt-nnue
until tail -n 3 /home/user/nnue-data/pcr_phase2.log 2>/dev/null | grep -q EXIT=; do sleep 30; done
python3 tools/pcr_pipeline.py dbuild:2000 dbuild:8000 deval:2000 deval:8000 dbuild:32000 deval:32000 > /home/user/nnue-data/pcr_phase3.log 2>&1; echo EXIT=$? >> /home/user/nnue-data/pcr_phase3.log
