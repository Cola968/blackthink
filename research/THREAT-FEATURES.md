# Threat reference extractor: semantics and representations

Status: reference code and independent fixture suite **IMPLEMENTED, NOT RUN**. The branch is isolated from production, evaluator, network format and H768 work.

## Exact semantics

- **Geometric attack**: a source attacks a target according to piece movement rules on current occupancy. Sliding attacks stop at the first blocker; pawn attacks are directional even when the target is empty. Absolute pins do not remove geometric attacks.
- **Pinned attacker**: a geometric source belongs to `Position::absolute_pins(color)`. This is a warning feature, not a legality result: a pinned piece may still capture along its pin ray.
- **X-ray**: a compatible rook/bishop/queen is found behind exactly one occupied blocker on a ray from the target. It is separate from direct attacks and does not imply a legal capture. Multiple-blocker x-rays are not encoded in this first reference.
- **Legal capture**: generated only from `generate_legal_tactical` for the actual side to move, filtered to captures. EP marks the captured pawn square. This explicitly avoids calling every geometric attack a legal capture.
- **King safety**: counts geometrically attacked adjacent squares around each king; this includes attacks from pinned enemy pieces and is not a king-move legality map.

## Implemented compared representations

1. **Victim-state bins**: 6 victim types × 8 overlapping states per perspective (48 bins): attacked enemy, defended enemy, loose enemy, multiply attacked enemy, x-rayed enemy, enemy attacked by a pinned source, own piece under attack, own loose piece.
2. **Attacker-victim relation bins**: relative attacker side × 6 attacker types × 6 victim types (72 bins per perspective). Counts retain multiple attackers and attacker identity.
3. **Compact square map**: 8 uint16 flag bits per square (occupied or empty) (geometric, multiple, x-ray and pinned-source flags for White/Black), 128 bytes; legal capture victims are separate two bitboards. This is diagnostic and retains square location, but is not yet a proposed neural input layout.

The returned reference struct is roughly 626 bytes of payload before alignment/padding (192 B victim states + 288 B relations + 128 B square flags + 16 B legal masks + 2 B king-ring counts); this is a source-derived estimate. The current reference scans source squares for each occupied target and perspective and runs one legal tactical generation. It is deliberately correctness-oriented, not an inference hot path. The smaller victim bins cost less input space but discard source identity/location; relations are a compromise; square flags retain location and are the largest binary expansion (512 map bits).

## Independent fixtures

`tests/test_threat_features.cpp` checks a direct legal capture, a pinned geometric attacker that cannot legally capture, a one-blocker x-ray that does not imply a capture, two attackers on one victim, attacker-victim type counts, and start-position/legal mask bounds. CTest target/name: `test_threat_features` / `threat_features`. **NOT RUN**.

After a lease:
`cmake --build <build-dir> --target test_threat_features -j2`
`ctest --test-dir <build-dir> -R '^threat_features$' --output-on-failure --parallel 1`

Incremental implementation is deliberately deferred until this independent reference passes. A future delta engine should recalculate source attacks crossing changed occupancy rays, all attack relations affected by source/destination changes, king-ring changes, and legal captures for the side to move. EP and promotions require explicit occupancy and piece-type deltas.
