# Lichess V11 + N3: 100-game cohort (read-only)

Start anchor: JEIM32bF, first documented game after switch from SEEQ.
Binary SHA256 b6358abbd2387fe832c382483fe7c78ee7a002353ae08bb6d93e2c31a9d37422; V11 source c75c056; N3 SHA256 ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e.
Do not start a second bot or change the running client.

Given a current Lichess PGN export that includes the anchor game:
```powershell
python report.py blackthink.pgn --out n3-cohort.json
```
For verified per-game identity use a JSON object mapping public game IDs to `{"binary_sha256":"...","net_sha256":"..."}` derived from trusted game-worker logs, not assumed solely from timestamps:
```powershell
python report.py blackthink.pgn --identity-json identities.json --profile-json blackthink-profile.json --out n3-cohort.json
```
Profile JSON is optional public profile snapshot; no credentials required. The report separates chronological games since the switch from individually verified N3 games and separates speed classes. Duplicate game IDs are removed, conflicting duplicates fail closed. It excludes prior games, unrated/non-standard games, unfinished/aborted and known different builds. Simultaneous games at the same second as the anchor are excluded unless verified. A missing anchor fails closed. Keep raw PGNs/logs and credentials local; publish only aggregate report and non-sensitive provenance. No training labels are generated. Do not equate public Lichess ratings with CCRL. Run `python test_report.py` for three synthetic regression tests.
