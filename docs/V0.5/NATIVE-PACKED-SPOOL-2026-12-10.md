# Native 32-byte packing candidate

Base b28a46ab7c3c706647add74fa168659e06781f07, experimental only.
The existing bt_selfplay already searches in-process; this patch adds an
opt-in --packed-spool <new_path> to its native driver. It emits BTDATA1-format
32-byte fixed records (little endian, occupancy + sorted piece nibbles,
side-to-move score, WDL, side, game index). It filters check positions,
capture/promotion best moves, mate/missing labels and |score|>1000 by default.
WDL is filled after the game finishes. Unfinished games are skipped unless
explicitly requested (unknown WDL 255). Existing JSON output and game policy
are retained. Never expose a raw spool as a validated trainer dataset.

Tests: built the C++ driver on Linux. Independent python-chess replay matched
every emitted byte for deterministic short native games with both finished-only
and unknown-WDL modes. Verified nonempty finished records and refusal to
overwrite an existing spool. All integration checks passed.

Not yet complete: per-worker production orchestration, atomic run manifests,
global exact dedup, game-separated train/validation, opening exclusions,
source parity, D1-D6, throughput on owner Windows. The existing direct packer
remains authoritative. Compare raw rows and final exported records before
using spool; do not replace or corrupt existing snapshots. Use a unique
new path per worker and reject any failed/truncated producer output. This
is a first native encoding step, not a claim of 2–4x end-to-end speed.
