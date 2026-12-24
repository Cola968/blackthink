#!/bin/bash
# D experiment, overlapped: the 32000-node labelling (node-limited, 1 niced worker on the 4th core) runs while the timed D2000/D8000 SPRTs run (3 cores).
cd /home/user/bt-nnue
L=/home/user/nnue-data/pcr_phaseD.log
python3 tools/pcr_pipeline.py dbuild:2000 dbuild:8000 >> $L 2>&1 || { echo EXIT=FAIL1 >> $L; exit 1; }
D=/home/user/nnue-data/pcr/D
( OMP_NUM_THREADS=1 taskset -c 3 nice -n 19 /home/user/venv-nnue/bin/python tools/nnue_rescore_par.py --source $D/set --out $D/rescored-32000 --teacher /home/user/nnue-data/bins/blackthink-datagen-c0bc11a --teacher-source "blackthink-datagen-c0bc11a (source c0bc11a)" --teacher-license "own engine (Blackthink), same project" --nodes 32000 --workers 1 >> /home/user/nnue-data/prelabel.log 2>&1; echo DONE32000 >> /home/user/nnue-data/prelabel.log ) &
python3 tools/pcr_pipeline.py deval:2000 deval:8000 >> $L 2>&1 || { echo EXIT=FAIL2 >> $L; exit 1; }
wait
python3 tools/pcr_pipeline.py dbuild:32000 deval:32000 >> $L 2>&1; echo EXIT=$? >> $L
