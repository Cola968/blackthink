# b500-lr3e5-s2 (RESEARCH_ONLY, no champion)
Play: Blackthink MAX-A2 sources (39f631be or claude/max-b-20261224), send uci-profile.txt.
Continue training: tools/nnue_train.py with the settings of config.json and --init-checkpoint checkpoint.pt (add --load-init-optimizer to keep the AdamW state).
Tools commit: 94503db79c4634e67d8152d28a023be09a5fc1b4. Seed 2. Teacher: own labels (Blackthink MAX-A2 search with Gen13, tools/gen17/own_label.py); no external engine. (Corrected: an earlier version of this file named Stockfish by mistake.)
Checked at backup time: this checkpoint.pt exports to exactly the payload of net.bnn.
