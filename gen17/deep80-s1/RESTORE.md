# deep80-s1 (RESEARCH_ONLY, no champion)
Play: Blackthink MAX-A2 sources (39f631be or claude/max-b-20261224), send uci-profile.txt.
Continue training: tools/nnue_train.py with the settings of config.json and --init-checkpoint checkpoint.pt (add --load-init-optimizer to keep the AdamW state).
Tools commit: f4e06e25543043abf298c5b48f777d839c94b54e. Seed 1. Teacher: own labels (Blackthink MAX-A2 search with Gen13, tools/gen17/own_label.py); no external engine. (Corrected: an earlier version of this file named Stockfish by mistake.)
Checked at backup time: this checkpoint.pt exports to exactly the payload of net.bnn.
