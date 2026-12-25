# norm-s2 (RESEARCH_ONLY, no champion)
Play: Blackthink MAX-A2 sources (39f631be or claude/max-b-20261224), send uci-profile.txt.
Continue training: tools/nnue_train.py with the settings of config.json and --init-checkpoint checkpoint.pt (add --load-init-optimizer to keep the AdamW state).
Tools commit: e84d0f6dbc4a3aa2a6c0893f295a11514d5c223a. Seed 2. Teacher: own labels (Blackthink MAX-A2 search with Gen13, tools/gen17/own_label.py); no external engine.
Checked at backup time: this checkpoint.pt exports to exactly the payload of net.bnn.
