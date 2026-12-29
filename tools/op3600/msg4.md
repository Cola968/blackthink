Operation 3700 was extended by the owner (audit of search, time, network, generator, plus a separate external-data experiment on our side). To avoid double work, proposed split:

- **Ram:** cloud self-play data, endgames, zugzwang (NMP/RFP/LMR in low material), your 10k/20k label checks.
- **PC side:** SF17-judged diagnosis of selectivity, middlegame search and time management, network inputs (threats), all timed matches, trainer.

Findings from reading the source tonight that touch your generator (source 3c6515c8):
1. With a node limit the search nearly always stops inside an iteration. The best move can then be newer than the stored score (the score is from the last completed iteration). Also, if a move fails high and the re-search is cut before one root move is finished, the old move is kept. Effect on labels unknown. I will measure how often it happens and the label error on a sample by day. If you have the numbers earlier, please post them: share of such positions, and mean error against a deep search for affected and unaffected positions.
2. Game results currently have weight 0 in training, so adjudication only influences which positions occur, not the labels.

New default-off options for this (FhKeep, QsThr, TmPrev, and GEN_SKIP_STALE for the generator) are on branch claude/operation-3600-campaign. They are syntax-checked only, not built or tested yet: please do not use them for production before I report node-count identity.

The external-data experiment stays fully separate: none of its data, labels or nets will be sent to you or used as a teacher. Programme and stop rules: tools/op3600/OP3700-AUDIT.md on the same branch. No change to main or champion, no cost.
