# N4 final milestone pack reuse safety

The existing milestone runner creates `milestones/25m-final` for logs, but the verified production pack lives in `campaign_root/pack`. The former trainer command hardcoded `milestone/pack` even for the final milestone. That path does not exist when the production pack is correctly reused.

The training pack is now passed explicitly from the milestone worker through the candidate loop and into the trainer. The intermediate milestone still uses its own `pack` directory; the final milestone uses the original production pack without a copy or export. The manifest hash is checked again against the recorded quality report before training. Existing quality gates, configured thresholds and state logic are otherwise unchanged.

Local unit suite: 4/4 passed, including a final-milestone regression fixture that has no `milestones/25m-final/pack`, verifies the actual path passed to the trainer, and verifies that the state reaches completion. The fixture mocks training; no real GPU or Windows restart was exercised. Run `python -m unittest discover -s tests -p test_n4_milestone_pipeline.py -v` on an isolated checkout. No production task or configuration changed.
