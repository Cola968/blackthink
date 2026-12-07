# Blackthink Lichess BOT deployment

This folder contains Windows controls for the official lichess-bot client. Start the script from this checkout after installing the official client and its dependencies in `work/lichess-bot/.venv`.

The runtime reads `C:\Users\astad\OneDrive\Desktop\Blackthink-Secrets\lichess-token.txt.txt` into `LICHESS_BOT_TOKEN`. It never writes the token to the config. The ignored local `config.yml` and the official client config select standard chess, Blitz and Rapid, one game at a time, and UCI. Only Blackthink is configured as the engine.

Current selected fallback: seeq source `8b3ed66a83bcc50960bb40589b2a62865c8a02c`, local Release+AVX2 binary SHA-256 `30bccc09ac45ccdd0620719dcb10754ad57aa75afdb523afc99adc0156dc6149`. The previous V0.4 binary is backed up as `engine-backups/blackthink-v04-rollback.exe`, SHA-256 `f3e45b1b3e7fdd8c18f557ac0db11e8704988af7c1c0aefae631474f99df0409`.

Use `start-blackthink.ps1` to launch and `stop-blackthink.ps1` to stop the PID recorded under `logs`. PGNs are stored in the local `pgn` directory. The current bot process started with seeq and remains alive. The latest client log reports Lichess rate limiting `/api/stream/event` and retrying. API authentication passed earlier and `/api/account/playing` currently reports no active games. Wait for the event stream to clear its rate limit before treating the bot as challenge-ready.
