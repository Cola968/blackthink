# Loss replay correctness, 2026-12-11

Based on local Claude's published 59d9756. Offline diagnostic only; no live
configuration, training, or engine source changes. The earlier loss audit
recreated FEN without game history and reused the same game context for
unrestricted and restricted root searches. These do not independently
reproduce game-state and search conditions.

Changes:
- Preserve initial FEN and full legal UCI move stack prior to the candidate,
  verify reconstructed FEN and played move.
- Use independent ucinewgame context for each fixed-node search; Blackthink
  clears TT and search histories on that command.
- Reject ambiguous account identity, skip parse errors and do not assign
  evaluation changes across missing adjacent move annotations.
- Distinguish mate scores from centipawn differences, incomplete/bound
  searches and same-move evaluations. Retain full artifact identity hashes
  and actual node/depth information.

Eight tests passed on Linux, including a real own N4 H256 50k-node replay
with the ec6316c engine source and a twofold repetition history (FEN alone
does not reproduce it). No real Lichess PGNs or N4b-B1 artifact available
here, so no change in count of actual loss candidates asserted.

On Windows, run original PGN audit afresh with this tool; old audit JSON
without move stacks cannot be replayed. Before replay, verify exact
binary and own net via the existing n4_live_preflight.py. Fixed nodes are
a screening comparison, not a reconstruction of actual live time or
proof of a wrong move. Restricted root searches distribute nodes differently.
Use the same engine, cold game context, both networks, multiple budgets,
and full history. A persistent best-move discrepancy warrants independent
deeper own-engine checks or exact rule/tablebase verification. Do not treat
self-reference as ground truth, use foreign labels, or feed screened cases
automatically to training.
