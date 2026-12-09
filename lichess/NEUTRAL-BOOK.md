# Lichess-only neutral opening book
Original 12 manually selected mainstream opening lines, six full moves per line, equal weights for each distinct position/move. No benchmark openings file or training labels were consumed. 127 entries, SHA256 5b42e225cfc704e4bd1265e9f4fca11201c25b6fea5c0c1bc543b103acd982a8. This is a diversity prototype, not proof of positive playing strength.
Use the official lichess-bot virtualenv and run:
```
python lichess/build_neutral_book.py --out C:/path/to/lichess-bot/engines/blackthink-neutral.bin
python -m unittest discover -s lichess -p test_neutral_book.py
```
After active games have finished and the existing supervisor is stopped, back up the ignored local config.yml, then merge ONLY this subtree under engine (keep engine binary, time controls, token and all other settings unchanged):
```yaml
engine:
  polyglot:
    enabled: true
    book:
      standard:
        - engines/blackthink-neutral.bin
    min_weight: 1
    selection: weighted_random
    max_depth: 12
    normalization: none
```
The file contains no entries after 12 plies independent of client max_depth convention. Check local installed client config schema before applying. No UCI book option, no access from selfplay generator, no automatic bot start.
Offline test: all 12 lines have legal book moves; 100 sampled games each traverse 12 plies and leave book. First moves c4 27, e4 26, Nf3 24, d4 23 (seed 42). No Lichess API request, no live engine config modified.
Use the existing stop-blackthink.ps1 only after checking no active games; verify supervisor stopped and no duplicate clients before any production benchmark. Keep the bot stopped until local jobs release CPU. No claim this suspension has already occurred.

For exclusion, once the verified idle bot has stopped, run local CPU/GPU maintenance under `python lichess/run_exclusive.py --bot-root <actual checkout> -- <maintenance command>`. This holds the same checkout OS lock as the supervisor and rejects a conflicting legacy process on Windows. Do not wrap an already-running training process. No process is killed; Windows process inspection failures refuse start. Two offline lock tests passed; the actual Windows launcher and the active generator must still be verified. No automatic task restart or API polling.
