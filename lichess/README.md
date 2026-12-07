# Blackthink Lichess BOT deployment

Windows wrapper for the official lichess-bot client. Uses the existing local
client, virtual environment, ignored config.yml, UCI engine, token and PGN
directory. No engine or rating change.

## Recover from disconnects / HTTP 429

The previous launcher started a single process and did not supervise it.
The replacement keeps an independent supervisor around the official client.
On unexpected exit (including a Windows pipe error), it cleans up its own
process tree, then restarts with increasing delays. The official client
enumerates ongoing games on startup; the supervisor cannot guarantee that
Lichess will preserve a game or its clock during an outage.

A logged HTTP 429 or API rate-limit message triggers a pause of at least
65 seconds, increasing on repeated failures, honoring a longer wait when
present in the official client's log. After five consecutive failures it
stops automatically; the failure count and cooldown persist across restarts.
No independent API health polling. The first launch waits 65 seconds to
allow the previous client's rate limit to clear. If a rate-limit message
is not emitted by the installed client, the supervisor cannot see it;
keep the official client updated and inspect logs. See Lichess API tips:
https://lichess.org/page/api-tips

## Windows migration

1. Do not shut down a playing bot just to deploy. Confirm the recorded legacy
   PID belongs to the old Blackthink client and that no games are active.
   Stop that verified legacy client normally; don't terminate unknown processes.
   Avoid all API probes during a 429 cooldown.
2. Copy the updated files from this feature branch into the existing local
   lichess directory, preserving ignored config.yml, PGNs, logs and token.
   The supervisor uses the same existing client paths as the previous launcher;
   optionally pass `-BotRoot C:\path\to\lichess-bot`.
3. In the existing directory run `python -m unittest -v test_supervise_bot`
   using the client's venv Python before launch.
4. Run `start-blackthink.ps1`. Inspect `logs/supervisor.log` for the client
   start and an established connection. Only then test with an unrated game.
   A process ID alone is not proof the bot is online.
5. Use `stop-blackthink.ps1` after games finish. This writes a cooperative
   stop marker; the supervisor stops only its managed client tree and logs
   confirmation. Do not use stop/start to bypass rate limits.
6. If the failure budget is exhausted, diagnose the actual error and then
   use `start-blackthink.ps1 -ResetFailures` once. It preserves the cooldown.

The token is loaded from the existing local token file into the child
environment. It is never written to config or printed by the supervisor.
Exact token strings are redacted from client output. Logs and runtime state
stay local and ignored.

Current selected engine source: SEEQ
`8b3ed66a83bcc50960bb40589b2a62865c8a02c1`. Release+AVX2 binary SHA-256
`30bccc09ac45ccdd0620719dcb10754ad57aa75afdb523afc99adc0156dc6149`.

## Validation status

9/9 unit/integration tests pass on Linux Python 3.12 with simulated client
processes, including pipe exit, rate-limit detection, persistent cooldown,
duplicate-instance protection and stop during cooldown. No real Lichess
requests are made by these tests. The Windows Job Object and PowerShell
launcher must still be exercised on the actual Windows host; the live
connection and match continuation have not been verified here.


## Independent Windows reconnect verification (2026-12-07)

- The supervisor records HTTP 429 and the server retry delay, but does not terminate a client that may still be serving an active game. Backoff applies if the client later exits unexpectedly; no extra API probes are made during cooldown.
- The Windows start script refuses to launch if it cannot inspect processes or finds a legacy direct `lichess-bot.py` process. The supervisor's exclusive lock prevents a second supervised instance.
- Validation on Windows: supervisor suite 9/9 passed; PowerShell parser accepted the start script. A casual Blitz challenge was accepted and the game ended by checkmate; the client remained running afterward. No rated game was started.
- The profile rendered normally in the browser during this check. Earlier endless loading was not reproduced, so its specific frontend cause remains unconfirmed. Repeated HTTP 429s were observed while multiple client processes had existed; duplicate clients and rate limiting are confirmed instability sources, but not proven as the sole cause of the profile symptom.
- This is a draft PR branch update, not a merge. The live client was not restarted.
