# Autonomous Blackthink rated matchmaking (Windows)

This is a one-time local configuration of the existing official lichess-bot client, not a second bot, a hosted service, or a recurring Codex task. The engine binary, EvalFile, token, existing hash and block lists are preserved. No network request is performed by the helper. It checks the installed client's config.yml.default before changing anything.

- Rated outgoing standard 3+2 challenges to randomly chosen eligible online bots (no preference for low-rated opponents).
- Four simultaneous games, one slot reserved for humans, one search thread per game.
- Incoming standard bullet, blitz, rapid and classical, rated or casual, subject to existing local limits.
- Matchmaking can run during games; native client timers, capacity accounting, decline filtering and rate-limit handling remain in force. Two minutes after a game is a target, not a fixed cadence: upstream imposes at least 60 seconds between new challenges and a ten-minute spacing while other bot games are active. Opponents may decline. Random matchmaking is not guaranteed to choose a different opponent every time. The incoming per-user concurrency limit is one.
- No separate API polling, no external AI calls, no rating manipulation.

## One-time setup

Use the existing local Windows bot checkout, its venv, and the same supervisor that currently runs the bot. Download/copy configure_autoplay.py from this branch into the existing supervisor's directory. The following PowerShell commands assume you are already in the official lichess-bot directory (containing config.yml, config.yml.default and .venv), and set $Helper to the downloaded script's path.

```powershell
$Python = ".\.venv\Scripts\python.exe"
$Helper = "C:\path\to\configure_autoplay.py"
& $Python $Helper .\config.yml --schema .\config.yml.default
```

If it reports already configured, do not restart merely for this change. If it reports changes are needed, wait until all games have ended, then stop only the existing verified supervisor normally using its established launcher procedure; do not terminate unknown processes. Never reset a rate-limit cooldown. Create a private backup directory outside the git checkout; this may contain a token, do not upload its contents.

```powershell
$Backup = Join-Path $env:LOCALAPPDATA "Blackthink-PrivateBackups"
New-Item -ItemType Directory -Force $Backup | Out-Null
& $Python $Helper .\config.yml --schema .\config.yml.default --apply --bot-stopped --backup-dir $Backup
```

If it succeeds, restart only the existing supervisor (start-blackthink.ps1). Verify its existing local log shows a successful connection and later a random outgoing challenge and completed rated match. Do not query Lichess repeatedly or start another client to validate. No extra ongoing Codex/Claude tasks are required; the official bot handles games itself as long as the PC stays on and the supervised client is healthy. For a permanent failure, inspect logs before restarting. No change to the live Windows host has been made by publishing this branch.

Run `python -m unittest -v test_configure_autoplay` to validate offline. Seven unit tests pass; the config keys were also checked against the upstream official config.yml.default. Actual Windows activation and games still need verification.
