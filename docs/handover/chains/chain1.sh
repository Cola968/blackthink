#!/bin/bash
# order (owner priority 2026-12-08): vref -> N2 confirmation -> B0/P3 evals -> phase 2 ; phase 3 waits for phase 2 (chain3.sh)
cd /home/user/bt-nnue
python3 tools/pcr_pipeline.py vref >> /home/user/nnue-data/pcr_phase1.log 2>&1
python3 tools/pcr_pipeline.py n2rep > /home/user/nnue-data/pcr_n2rep.log 2>&1; echo EXIT=$? >> /home/user/nnue-data/pcr_n2rep.log
python3 tools/pcr_pipeline.py eval:B0 eval:P3 >> /home/user/nnue-data/pcr_phase1.log 2>&1; echo EXIT=$? >> /home/user/nnue-data/pcr_phase1.log
python3 tools/pcr_pipeline.py heval:B0 gen:P1 build:P1 gen:P2 build:P2 eval:P1 eval:P2 > /home/user/nnue-data/pcr_phase2.log 2>&1; echo EXIT=$? >> /home/user/nnue-data/pcr_phase2.log
