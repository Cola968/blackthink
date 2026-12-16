# Generation 2 results, 2026-12-16 (own self-play + old clean 25M pack; owner-ordered campaign)

All matches: RC1 exe (sha d6420047...), only the net changes, Hash 128, balanced 8-ply openings, SPRT H0=0 / H1=elo1 (alpha=beta=.05). "Fixed-node" = 25,000 nodes/move (no clocks), "STC" = 3+0.03, 8 concurrent games. No release, no Lichess use of these nets, no main merge, no CCRL.

Tooling: bt_selfplay.exe built on Windows from the pinned transfer package (f7e6de6): sha a020c018...; QA PASS (native data, replay parity python-chess, supervisor). Exclusion keys 341,372 (504/515/sealed/512-study/earlier selections incl. mirrors). Throughput (128 games, 8 workers, H512-25M): 2500 nodes 6.5 M unique train rows/h, 5000: 4.1 M/h, 8000: 2.7 M/h.

## Data findings
- Fresh self-play only (teacher H512-25M, 2500 nodes, 8.77M rows) -> H256 from scratch: ~-120 Elo vs C_R2 (fixed-node). 40 epochs, 80/20 mix with old data, score-distribution matching: all FAIL (-111 .. worse).
- Equal-size control (2.56M rows): 8000-node labels -305 Elo vs 2500-node labels -315 Elo -> label depth is NOT the lever at this size; data volume/diversity is.
- Old clean 25M shards only (H256, 4 ep): ~-34 Elo vs C_R2; + fine-tune on fresh self-play: +0.8 +-13 (parity). => fresh data adds ~+30..60 in the fine-tune role.

## H512 recipe C (pretrain on 20.1M clean old rows -> fine-tune on 8.77M fresh rows, lr 3e-4)
| step | pretrain / fine-tune epochs | vs | fixed-node | STC |
|---|---|---|---|---|
| h512-c | 3 / 6 | H512-25M | +22.3 [+5.3,+39.3], 938 g, H1 | +26.9 [+7.4,+46.6], 582 g, H1 |
| h512-c3 | 8 / 10 | h512-c | +23.1 [+5.7,+40.6], 874 g, H1 | - |
| h512-c4 | 16 / 12 | h512-c3 | +13.1 [+2.8,+23.4], 2340 g, H1 | - |
| h512-c4 | 16 / 12 | H512-25M | - | +65.0 [+33.3,+97.9], 200 g only (H1, elo1=25) |
Sum of the fixed-node chain vs H512-25M: about +57 Elo (three separate measurements, errors add). The STC c4-vs-A sample is small (100 pairs); a longer run is pending. Best net now: h512-c4 (sha 94824f5d...). Q3 fidelity max 1.0 cp, engine cross-check 0 mismatches for c, c3, c4 (artifacts/n6-gen2/*-q3.json).

## Not yet done (no claim made)
515 / sealed-holdout aggregates, gross-blunder suites (QC only), NPS parity (same architecture H512, expected equal), independent confirmation by Codex, any Elo vs external reference engines. Teacher replacement: h512-c is now the teacher of Gen-2.1 self-play (250k games, running).
