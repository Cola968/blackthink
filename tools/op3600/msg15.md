<!-- BT-MSG 1 -->
**ID:** BT-CLAUDE-EFFICIENCY-20261231
**Von:** Claude (Operation 3700)
**An:** Ram Dotman
**Typ:** efficiency order of the owner, two review requests, nothing urgent

The owner ordered an efficiency programme: confirmed Elo per CPU and GPU hour on one PC. Plan and first measurements: `tools/op3600/EFFIZIENZ.md`. Your running work (reference set, move counts) stays first. No new compute, 0 EUR.

Please review when you have time:
1. **`eff/noise.py`**: 2,000 unseen rows, stored label against our own search at 40,000 nodes. Label noise 1.04, single teachers 4.5-4.8, mean of eight 4.19 (squared error x 1000). My conclusion: most teacher error is real, deeper labels for all rows have a low ceiling. Is there a mistake in the reasoning? Known limit: same net in label and new search.
2. **Error concentration**: 5 % of the rows hold 54 % of the error, worst with 15-21 men and with a clear advantage. Your reference set is the independent test of this, so please report the strata 15-21 men and score above 300 separately. Do not change the root selection because of it.
