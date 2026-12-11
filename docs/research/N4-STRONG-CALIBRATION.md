# Strong reference calibration
CCRL Blitz list snapshot 2026-12-05, source and snapshot digest in config.
These are rating anchors, not certified local binaries: obtain the exact
64-bit releases (do not substitute other versions), record trusted archive
and executable hashes, license, UCI IDs; create local JSON keyed by anchor
name and Blackthink with path, sha256, uci_id. No foreign labels or nets.
Use 1 thread, 128 MB hash where exposed, disabled Syzygy/own book. Verify
external engines support equal conditions and time-control behavior.
Prepare on the Windows host, using a distinct UHO source in the existing
one-line UCI format (not self-play training openings):
python tools/n4_strong_calibrate.py prepare --config configs/calibration-v12-strong.json --binaries local.json --runner fastchess.exe --net n4.bnn --openings uho.txt --out work/calibration-v12-strong
Run only with quiet CPU and exclusive resources; never overwrite raw PGNs:
python tools/n4_strong_calibrate.py run work/calibration-v12-strong/plan.json --exclusive-resources
python tools/n4_strong_calibrate.py audit work/calibration-v12-strong/plan.json --ordo ordo.exe
Opening colors paired; 40 pairs per opponent (400 total games), 120+1 seconds
on this CPU, not officially normalized CCRL time. Rule terminal only
(claim_draw=False; actual third occurrence/100 halfmoves). No adjudication
by score. Incomplete/invalid/technical pairs excluded in full. Any candidate
technical loss blocks estimate; >2% excluded games or <20 valid pairs at
any anchor likewise blocks it. Score outside 8–92% calls for new anchors.
Report local maximum likelihood Elo with opening-cluster paired bootstrap (same sampled opening indices across all anchors)
and reference rating uncertainty (not a formal CCRL estimate; unknown
cross-anchor correlation and time/hardware effects not captured).
Optional Ordo single-anchor diagnostic only on clean PGN. Verify actual
fastchess pairing, clock, and crash behavior on each local binary before
full campaign; external matches not qualification SPRTs.

The 95% sensitivity interval retains all-win and all-loss bootstrap samples.
A null endpoint in ci95 means an unbounded interval, not a narrow estimate;
ci95_finite must be true before interpreting both limits as finite.
This remains a local calibration, not an official CCRL result.

## Windows reference acquisition (2026-12-11)

No compiler is needed for MadChess 3.3: the author's download page lists the
self-contained Windows release (x64 selected for the anchor).
- https://www.madchess.net/downloads/
- https://www.madchess.net/wp-content/uploads/softwarereleases/MadChess-3-3.zip
  (author link, archive bytes not retrieved here).

DiscoCheck: original lucasart/chess repository is no longer available.
Lucas Chess identifies its bundled engine as DiscoCheck 5.2.1:
- https://lucaschess.pythonanywhere.com/thanks
- https://github.com/lukasmonk/lucaschessR6/tree/373425c6c2b71125b9138e8b752505356db8d0a1/bin/OS/win32/Engines/discocheck
- Windows EXE Git blob da9b16e7f6884ef31921809eac953d5eceb9f330, 717312 bytes
  (GitHub metadata observed; PE architecture and UCI version not locally verified).
  Acquire the pinned distribution, preserve licence/source information, and
  verify PE x64 AMD64 and exact UCI identification before use. Directory name
  win32 is not proof of executable architecture. If not x64/5.2.1, reject.

Zurichess Neuchatel:
- https://bitbucket.org/zurichess/zurichess/downloads/
- https://oge.nnadi.org/1/families/zurichess.html
- https://rwbc-chess.de/download (historical Windows archive index).
  Exact Windows release file and hash not confirmed here. Do not circumvent
  security warnings or use an unverified binary. Exact source/tag plus a
  verified Go toolchain remains a fallback.

These links are acquisition leads, not a local qualification or Elo result.
For every acquired reference, preserve source/version and license, compute
archive/executable SHA-256, inspect architecture, UCI ID and options, then
run a short legal-move and paired-clock smoke test. Reject a version or
architecture mismatch; never reuse an anchor rating for a substituted engine.
