# deep80-s1 (RESEARCH_ONLY, no champion)
Play: Blackthink MAX-A2 sources (39f631be or claude/max-b-20261224), send uci-profile.txt.
Continue training: tools/nnue_train.py with the settings of config.json and --init-checkpoint checkpoint.pt (add --load-init-optimizer to keep the AdamW state).
Tools commit: f4e06e25543043abf298c5b48f777d839c94b54e. Seed 1. Teacher: Stockfish 19 labels (external, GPL program used as a separate process; no code or net of it is included).
Checked at backup time: this checkpoint.pt exports to exactly the payload of net.bnn.
