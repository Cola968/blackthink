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

## Follow-up: cooldown parsing (2026-12-08)

The upstream client logs waits such as `Waiting 0:01:00 seconds until next
request.` (see https://github.com/lichess-bot-devs/lichess-bot/issues/943).
The earlier parser read only the leading zero; the minimum 65-second guard
covered a one-minute wait but not longer explicit waits. The supervisor now
parses hours/minutes/seconds (including fractions) as well as numeric seconds.
Regression tests check a 150-second formatted deadline persists before the
client exits and survives supervisor restart without API probes. Eleven
simulated Linux tests pass. The patch does not establish why the profile
sometimes fails to load or why an individual challenge stays unanswered.

Local activation remains a Windows task, after a verified idle game slot:
use the complete supervisor/start/stop set from this branch, preserve local
configuration and cooldown state, verify that only one client is running,
then check whether the client really receives and accepts a single unrated
Standard Blitz challenge (3+2) and finishes it. Collect redacted client logs
if it does not. Verify `challenge.modes` admits the intended rated/unrated
mode, time/increment limits include 3+2, and speed/variant filters are correct.
Do not repeatedly probe or send challenges during an HTTP 429 cooldown.

## Incoming Rapid 1+13 challenge (2026-12-08)

The screenshot reports a time-control refusal, not a disconnected bot.
The client's filters use seconds (`min_base`, `max_base`, `min_increment`,
`max_increment`), independently of the speed category. A 1+13 Rapid game
needs base 60 and increment 13. The actual ignored Windows config is not
available in this sandbox; either clock bound could be responsible.

The updated Windows launcher passes `--ensure-rapid-clock`. Under the
supervisor's exclusive lock, before starting the client, the local config is
updated atomically only if needed to admit this clock, Rapid and casual mode.
Existing broader clocks and other modes are preserved, as are engine settings,
variant filters, block lists, matchmaking and one-game concurrency. YAML
formatting/comments may be normalized; values are preserved. No API request
or token logging is involved. Launch refuses an invalid or inaccessible config
instead of guessing. See upstream configuration documentation:
https://github.com/lichess-bot-devs/lichess-bot/wiki/Configure-lichess-bot

Deploy the complete files on Windows only after verifying no active game.
Run `python -m unittest -v test_supervise_bot test_challenge_clock` using the
existing client venv. Then start the supervisor normally and check for the
configuration confirmation in its log. Test exactly one 1+13 casual Standard
challenge after the cooldown, and preserve the game/clock and client logs.
Passing the offline tests does not establish that the live client is updated.


## Independent Windows reconnect verification (2026-12-07)

- The supervisor records HTTP 429 and the server retry delay, but does not terminate a client that may still be serving an active game. Backoff applies if the client later exits unexpectedly; no extra API probes are made during cooldown.
- The Windows start script refuses to launch if it cannot inspect processes or finds a legacy direct `lichess-bot.py` process. The supervisor's exclusive lock prevents a second supervised instance.
- Validation on Windows: supervisor suite 9/9 passed; PowerShell parser accepted the start script. A casual Blitz challenge was accepted and the game ended by checkmate; the client remained running afterward. No rated game was started.
- The profile rendered normally in the browser during this check. Earlier endless loading was not reproduced, so its specific frontend cause remains unconfirmed. Repeated HTTP 429s were observed while multiple client processes had existed; duplicate clients and rate limiting are confirmed instability sources, but not proven as the sole cause of the profile symptom.
- This is a draft PR branch update, not a merge. The live client was not restarted.

## All supported real-time clocks (2026-12-08)

The 2+1 screenshot shows a pending challenge, not a confirmed decline.
An unreachable event stream, a busy game slot, a server cooldown, or a
challenge filter may contribute; a green account dot does not prove that
the event stream is healthy. The Windows launcher now uses
`--ensure-all-clocks` (the previous argument is a compatible alias).
Before starting the official client, the supervisor expands the local
clock range to 0–10800 seconds base / 0–180 seconds increment, admits
Bullet, Blitz, Rapid and Classical and both game modes. A configured
bot-only bullet increment requirement is disabled. Other filters,
including block/allow lists, variants, concurrency and matchmaking,
are unchanged. No automatic correspondence enablement: a long-lived
game must not unexpectedly occupy the sole game slot. UltraBullet is
not supported by the Lichess Bot API. Official bounds:
https://github.com/lichess-bot-devs/lichess-bot/blob/master/config.yml.default

18/18 offline Linux tests pass, including the previous cooldown and
single-instance tests; no actual API requests or Windows changes made.
The supervisor also logs an outstanding cooldown before waiting.

Windows rollout: first check the current client and active games; preserve
the local token, PGNs and stored cooldown. Deploy this complete branch
only with a verified idle game slot. Keep a single client. Check the
redacted logs for the actual event stream connection and challenge events.
After cooldown, send one casual 2+1 challenge; record challenge receipt,
accept call and gameStart timestamps, and complete the game before testing
3+2, 1+13, 10+5 and a Classical clock individually. Target <2 s from event
receipt to accept request with a free slot and healthy connection (not a
guarantee of server acknowledgement). If a challenge still waits, check
whether the event was received; if received, inspect decision/accept
response and queue status. Do not spam challenges or bypass Retry-After.
If no event arrives, diagnose the existing official stream connection;
do not launch a parallel poller or restart a playing client.
No engine/NNUE change, no live test or deployment claim.

## Game-start reliability (2026-12-08)

Screenshot of a 3+0 casual game: both clocks remain at 3:00, no moves
and Blackthink is reported to have left. The screenshot does not distinguish
an official client's inactivity abort (upstream default 30 seconds), an
engine startup failure, an exited worker, or a dropped game stream.
Source for the configurable inactivity timer:
https://github.com/lichess-bot-devs/lichess-bot/blob/master/config.yml.default

This patch fixes reproduced supervisor faults, not an asserted root cause
of that specific live game:

- A worker's 403 log line no longer kills a still-running client.
  A startup 401/account authorization error is classified only after
  actual process exit. Generic 403 does not stop automatic recovery.
- EOF of the log pipe no longer kills a running client. The process exit
  code is logged; old expired rate-limit notices no longer classify a later
  unrelated exit as a new rate-limit failure.
- A second supervisor using the same bot checkout and different log
  directories is rejected by an additional checkout-scoped OS lock.
- Windows launcher enables an offline UCI preflight under those locks:
  exact configured executable, cwd and UCI options, ping, legal opening
  moves as white and black, clean exit. It fails closed before connecting
  if binary, dependencies, options or search are broken. Windows headless
  error dialogs are suppressed in the supervisor and inherited by children.
  Preflight makes no API calls; it removes the bot token from the engine env.

24/24 Linux tests passed, including an actual compiled Blackthink UCI
binary, invalid option/missing executable, log EOF and worker 403
regressions. Windows process behavior still needs a local check.

For Windows acceptance, verify the current deployment/commit, actual
client and config version and no ongoing games before replacing the
wrapper set. Keep one client and preserve the existing local state.
Set BT_ENGINE to the exact live binary and run all three test modules
in the existing venv (test_supervise_bot, test_challenge_clock,
test_engine_preflight). Use the launcher and inspect the offline
preflight result before challenging. Do not start a second poller.
After cooldown, test one casual 3+0 challenge, make the first move
promptly if Blackthink is black, log gameStart, first gameFull, UCI
handshake, first move POST response and gameFinish, separately test
White and Black. On a failure retain the full redacted traceback,
game ID, stream status, engine exit code and whether the official
client actually called abort or resign. Compare the configured
engine.abort_time with the elapsed time; do not claim the timer caused
the exit without evidence. No rated games until casual matches work.
