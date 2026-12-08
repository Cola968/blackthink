# Rated Blackthink BOT play (Windows)

This is an opt-in configuration change, not a deployment. Do not start a second
client, interrupt a game, reset the cooldown or change main/N2/NNUE data.

1. Locate the existing official lichess-bot client, the ignored local config,
   its Python environment and the supervised Windows launcher. Verify there
   is no game currently in progress before stopping any verified bot instance.
   Respect persisted HTTP 429 cooldown; no repeated API probes.
2. Keep the known stable, verified UCI engine/net. Check UCI ready and legal
   moves; do not deploy experimental candidates. Leave GPU/N3 data generation
   untouched. Limit game search to one CPU thread initially if local CPU is
   busy. Verify that there is sufficient CPU headroom and no hard resource
   conflict. Preserve token, hash, and other engine options.
3. Run the helper tests using the installed client's Python:
   `python -m unittest -v test_configure_rated`.
   Inspect the installed client's config schema and existing private config
   locally. Do not print the token or config.
4. Dry run `python configure_rated.py CONFIG`, then apply with
   `python configure_rated.py CONFIG --apply --backup-dir PRIVATE_DIRECTORY`.
   PRIVATE_DIRECTORY must already exist outside any Git checkout.
   Start only with the existing supervisor. Confirm actual connection and
   finish one casual game without disconnects, illegal moves or time issues.
5. After the game, gracefully stop the verified supervised client; use the
   helper with `--rated --apply --backup-dir PRIVATE_DIRECTORY`. Restart with
   the existing supervisor, keeping cooldown. Accept voluntary human and bot
   challenges in standard blitz/rapid, rated or casual; outgoing matching only
   challenges bots in rated 3+2 after 10 idle minutes by default. For a sustained rated run, the optional
   `--idle-minutes 2` reduces that interval, avoids similar challenges to
   declining bots, and keeps one concurrent game. Respect the supervisor's
   existing cooldown and never retry during HTTP 429. One game concurrently.
   Existing allow/block lists and rating restrictions remain in effect; review
   those if they prevent desired human challenges.
6. Verify one completed rated game and record its public game ID, result,
   time control, opponent type and observed profile rating. Report provisional
   status separately. Do not claim a rating merely from a running process.
   Do not arrange result manipulation, select easy victims, resign intentionally,
   or use a normal human account. Play to win. Never commit private config,
   backup, token, or sensitive logs.

No change to the live bot is made by this branch.
Upstream config: https://github.com/lichess-bot-devs/lichess-bot/blob/master/config.yml.default
API: https://lichess.org/api#tag/Bot
