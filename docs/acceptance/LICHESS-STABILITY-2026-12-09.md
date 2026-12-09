# Lichess stability check — 2026-12-09

## Confirmed live state

- The authenticated account is the BOT account `Blackthink`; credentials were read at runtime only and are not present in the client configuration or this report.
- The official `lichess-bot` client connected and logged that it was awaiting challenges. Rated matchmaking challenged `abcd_engine`; the opponent accepted, and the client submitted engine searches.
- Lichess `GET /api/account/playing` returned exactly one active game. The process connection check found one established Lichess HTTPS session owned by the game worker; no second connected bot client was observed.
- Public PGN headers for game `BOJ7tihU` confirm `rated bullet game`, `Variant "Standard"`, and `TimeControl "120+1"`. This verifies a real rated 2+1 game was started. It was still active during verification; no process was stopped or restarted.
- The engine in the live configuration is the already tested SEEQ release binary. One UCI search thread is used; the engine does not advertise a `Threads` UCI option, so none is passed.

## Cause and configuration

The earlier endless challenge handling was explained by `challenge.modes` containing only `casual`. It now contains `casual` and `rated`. The standard variant accepts Bullet, Blitz, Rapid, and Classical. Clock bounds are 0–10,800 seconds base and 0–180 seconds increment, so 2+1 and 1+13 are inside the accepted range. The offline challenge-clock helper also has boundary coverage for these controls.

The active configuration has `challenge.concurrency: 4`, `games_reserved_for_humans: 1`, human preference, bot challenges enabled, and no bot-only restriction. Rated matchmaking is enabled during games, with one-minute challenge spacing and a fine challenge filter to reduce repeated declined offers. The supervisor uses an exclusive lock, reconnect backoff, and honors reported rate-limit cooldowns; it does not make separate health-poll requests.

## Verification limits / follow-up

- Verified live evidence is the connected event stream, active-game API response, current engine search log, and PGN headers. The game result is not yet available because the game was still in progress.
- Windows process inspection initially required elevated access. It showed two nested supervisor executables and one client/worker tree; only one established Lichess HTTPS session was present, owned by the active game worker, and the account reported one active game. No process was stopped while the game was active. The extra supervisor layer was not independently explained, so future startup checks should continue to verify the exclusive lock and connected-session count.
- No HTTP 429 was observed in this session. The reconnect path retains the server-provided wait and applies a minimum 65-second cooldown after rate limiting.
- The requested V11 source branch/commit is not present in this local checkout. The live bot therefore remains on the stable SEEQ binary. The existing N3-vs-N2 10+0.1 repeat was interrupted after 45 completed games when the Lichess stability issue took priority; this partial run is excluded from all strength claims and must not be resumed as if it were a clean complete result.

## Reproducibility evidence

- Client log: `lichess/logs/supervisor.log` (local only; may contain operational details and is not included here).
- Runtime config: `work/lichess-bot/config.yml` (token field remains empty; token is supplied through the process environment at runtime).
- Offline regression checks: 29 tests across supervisor, clock-filter, UCI preflight, PGN engine identity, and secret-isolation suites; 26 passed and 3 were skipped without `BT_ENGINE`. With the tested engine supplied, all 3 UCI preflight tests passed.
- Game: [lichess.org/BOJ7tihU](https://lichess.org/BOJ7tihU)
