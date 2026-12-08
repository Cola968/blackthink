# Overnight pipeline guardrails – independent audit, 2026-12-09

This is a candidate fix on a separate branch, not deployed to the active VM.
Do not interrupt the active generator or start a duplicate. Apply only at the
next safe pipeline restart after Claude checks its live script and state.
No change to main, dataset, model, or live bot.

Observed defects in the previous script:
- nnue_dataqc.py writes D1–D6 results but does not exit nonzero for failed gates.
  The original pipeline explicitly gated the new pack, not the mixed pack.
- do_kit returned success even after a failed push or worktree creation, so a
  local stage marker could prevent remote publication retries.
- sprt logged process errors but always returned success, allowing a games
  marker even after an engine crash.
- An old nonzero generator EXIT line could trigger a restart even if the
  previous generator was still running.

Candidate:
- Explicit mixed-pack gate before the kit and training; reject missing/false report.
- Separate local kit and successful publication markers. Failed publication
  retains the local kit and is retried on resume/end.
- Propagate failed SPRT exit status, preserving completed pairs for restart.
- Do not restart based solely on a stale nonzero EXIT line while a generator
  process is present.

Validation in isolated Linux environment: bash syntax passed; mocked
positive/negative/missing QC, failed/successful publication retry, failed SPRT
and stopping the match suite on first failure all passed. No actual generation,
training, transfer, VM operation or Lichess calls were made; end-to-end status
remains unverified. Confirm exact live script and markers before any deployment.
