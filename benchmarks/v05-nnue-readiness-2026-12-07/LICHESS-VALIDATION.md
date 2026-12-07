# Lichess Integration Verification

Date: 2026-12-07 (Europe/Berlin). Scope: independent verification of PR #7 and the already-running Windows bot. No token, environment dump, or secret path is recorded.

## PR #7

PR #7 (`codex/lichess-reconnect` → `codex/lichess-integration`) remains a draft and was not merged. The original supervisor treated an HTTP 429 log line as a reason to kill its client immediately. That can terminate an active game's stream and lose clock time. The follow-up on the PR branch keeps the client alive during a 429, records the server delay for a later unexpected restart, and avoids extra API probes during cooldown. The Windows start script now fails closed if it cannot inspect processes and refuses to launch alongside a direct legacy `lichess-bot.py` process. The supervisor's lock covers duplicate supervised launches.

Updated PR head: `8cfe2d45fac7d4b3b54757794c50c9f7e1ee42f8`. This is a draft PR branch update, not a merge or release deployment.

## Windows verification

- `python -m unittest -v test_supervise_bot`: 9/9 passed on the prepared Windows venv. Coverage includes 429 recognition/backoff, keeping an active child alive after 429, persisted cooldown, single-instance lock, stop during cooldown, child pipe failure, and healthy-run reset.
- PowerShell parser accepted `start-blackthink.ps1`.
- The existing client was not restarted. A casual Blitz challenge was accepted; game `42IWV0EP` ended by checkmate at 21:58:25. The foreground client session remained alive after `Process Freed` for the one-game slot.
- Live logs showed UCI clock values being passed to Blackthink and the game reaching mate without a time forfeit. This confirms one Blitz game only; Rapid behavior has not been live-tested.
- A browser view of `https://lichess.org/@/Blackthink` rendered the BOT profile normally, with challenge/profile controls. The reported endless loading was not reproduced. Its precise frontend cause is therefore unconfirmed.
- Earlier duplicate clients under the same BOT identity and repeated HTTP 429s were observed. This confirms duplicate clients/rate limiting as a real source of eventstream instability, but does not prove they caused the profile-rendering symptom.
- A later CIM process inventory attempt was denied by the Windows host (`no access to a CIM resource`). The live foreground session is observable, but a fresh independent system-wide process count could not be made. Do not stop or restart it while it may be serving a challenge.

## Acceptance limits and next checks

The active client completed a real casual Blitz game and stayed connected afterward. A rated game, Rapid game, prolonged reconnect soak, and recovery from a network interruption during an active game have not been independently demonstrated. The profile loading issue needs another browser check if it recurs. Keep the bot on one supervised instance, use cooldown without killing live clients, and inspect Lichess eventstream state before any manual stop.

## Post-cooldown reconnect observation

After the rate-limit cooldown, the foreground client session remained open for a further 90 seconds without another 429/reconnect warning. This is consistent with a healthy resumed eventstream, although no explicit HTTP 200 status was captured; treat reconnection as operationally observed, not protocol-level independently proven. The client was not restarted.

## Engine identity

The Lichess config points to the frozen V0.4 SEEQ `blackthink.exe`. Its source commit is `8b3ed66a83bcc50960bb40589b2a62865c8a02c1`; independently recomputed SHA-256 is `30bccc09ac45ccdd0620719dcb10754ad57aa75afdb523afc99adc0156dc6149`. This identifies the configured executable; no engine source or NNUE weights were changed for this integration work.
