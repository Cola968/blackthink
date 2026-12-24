#!/bin/bash
# N3 data generation (STRENGTH-PLAN amendment 8): N2 teacher, native generator, frozen worktree /home/user/bt-n3gen (detached bf9badd). Restart-safe: rerun this script.
export PATH=/home/user/venv-nnue/bin:$PATH
cd /home/user/bt-n3gen
S=/home/user/nnue-data/n3
python tools/nnue_datagen_native.py --engine build/blackthink --native build/bt_selfplay --eval-file $S/N2.bnn --source-commit bf9badd022f1536c967de8b386a117e0017467c5 --out $S/data/N3 --games 190000 --workers 4 --seed 4242003 --nodes 4000 --fast-nodes 400 --hash-mb 16 --random-plies 8 --max-plies 300 --sample-every 3 >> $S/gen_N3.log 2>&1
echo EXIT=$? >> $S/gen_N3.log
