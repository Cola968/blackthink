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
