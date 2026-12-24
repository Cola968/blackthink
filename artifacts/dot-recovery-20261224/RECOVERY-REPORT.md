# P0 recovery audit — 2026-12-24, 19:50 CET

**Disposition:** historical inference recovery successful; exact AVG3 + optimizer state still unavailable. Nothing produced here changes defaults, MAX-A2 or Champion.

## Verified recovered bytes
The private ChatGPT Library archive Blackthink-ChatGPT-Research (parts 1–3) contains nine original BTNN inference networks. Every recovered SHA-256 matches the historical archive manifest; all nine independently loaded with explicit UCI EvalFile and returned a legal move on MAX-derived Linux executable SHA c25055fd7a34a350e1d3a0bb806cfea860b9560f99e62466d0713284b82374bb. No fallback. Internal BTNN format checks passed. The two most relevant originals are in this isolated branch (commit 615d3486edfbc556963061192f15de1ed0c62c22).

| Net | SHA-256 | Status |
|---|---|---|
| Gen13-c0 (BT-A2 H512) | 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96 | strongest historical externally calibrated recovered baseline |
| N7-A Mirror seed1 (BT-A3 H512) | 1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9 | positive historical fixed-node; TC unconfirmed |
| Gen12 c0 | 5bec482b2f0fa3947e8c8d66f49cdd499beb351e9f28ed95884e6ddee329109b | historical |
| A11W | dbf0e5be384abd5a3a49522081229fffb179568844c9ac6e702e9939fe512734 | historical |
| A10W | 7bba17ce3bacee802fc81a84745efeb7240405ad581ce93fbb2245603938dcc3 | historical |
| A8F | 5816a0123d8b59fc594de201cd51d911c6790a8ae1fb0a8e1102db563e9c9a47 | historical |
| H512-C4 | 94824f5d7e8322acb3deed78493249f14282961e67a72bb67243c117df7796a7 | research |
| H512 scratch25M | 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9 | research |
| N5.1 C_R2 H256 | 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5 | historical |

Archived Gen13 quick external calibration: 600 games, 10+0.1, estimate 3332 [3310,3355]; source file name and NETWORKS.md identify Gen13-c0, but its report heading says A11W; do not treat as new independently verified absolute rating. N7-A archival paired PGN re-count 99W/227D/64L, 390 games, 25k nodes vs Gen13; archived +31.3 [9.5,53.3], one seed only.

The two uploaded Git blobs have matching size and Git-object identity; independent remote SHA-256 readback by Claude requested. Other originals remain in the owner-private Library and cloud copy. The files are inference exports, not optimizer-bearing training states. Dequantized warmstart requires explicit import/export parity and correct mirror mapping; it cannot recreate missing precision, Adam moments or sampler/RNG.

## Exact missing targets
Source: private `claude/dataforge-ultra-qs:docs/V0.7/A3-H512-HANDOVER-2026-12-22.md` blob f0366ec3eb9d325d673c81872007c5981d0b882d.
- gen2-run/n7/h512-n7a-g14m-avg3.bnn — 49aef5912e8801ee738cb8a99f809ff11500dcd597244f4df16d8ccd036cdd22
- gen2-run/h512-n7a-g14m/avg3.pt — 6848393f71e8fb7eb8db2d39cce7796a29751ea42fa979f5eff3a4535bd03e1f
- epoch-18.pt — eaf0cba694783cc6490d50f18626ea8cf2e7e6ceafb82638d37b55cf203e27be
- epoch-19.pt — c0334cbdfd048196ca005ef1918b47f03f7c986cc61f570c4c3f98437b2a5f82
- epoch-20.pt — a34e88d08ea5b1f4d74d00452f8a4d6c351a65549c1379c1248e443201c5b4a0
- parent Gen13 checkpoint h512-a13c0-best.pt — 6cfa3b28c4d1167dc369c69d3e2463961f4dca7822e75a1448392fd546546f80
- mirror-state-backup folder: documented 26 local files; exact optimizer training state not found.
MAX source pinned 39f631be163c849088ffe4aa9b77fdf59b7fd0fe. No authenticated exact PGO executable. Actual AVG3 recipe: A3 H512, seed6, 20 epochs, batch16384, QAT, LR .0002→.1 final ratio, WDL0, init Gen13 c0, pack d7e890e179f3b9b702686bb605d4de389c776721dc7aa33d60975d452ce2c6a3. Hash/recipe alone do not reconstruct bytes.

## Search coverage and limits
- 13 current branch refs (12 unique trees) and 12 selected historical commit trees, all complete, checked filenames, archive/weight sizes and potential renamed binary candidates. 195 unique commit messages screened. Tags empty; earlier release/actions checks no available releases/artifacts, selected 54 PR metadata and relevant file histories. No exact AVG3; no claim about unreachable objects or unexamined branches. No LFS pointers in inspected relevant trees; no permission to fetch unavailable data. Three protected analysis/holdout archives not opened.
- 20 relevant owner-private Library ZIP archives inspected, 13 additional technical archives contained no candidate weight, binary, or nested archive; nine verified models only in parts 2/3. Targeted history search found documentation, not model bytes. 
- Local cloud corpus before library restoration: 433 files >=25KB, 235 ELF/PE/static, 3,216 header markers screened; no valid embedded historical model. MAX UCI loads sidecar blackthink.bnn, no embedded checkpoint; bare executable cannot recover missing bytes. 53 local notebook source JSONs, 134 cells with no saved execution outputs; previous cloud artifacts are research-only. Kaggle started after loss of local Champion bytes; current external calibration uses research nets and no recovered AVG3.
- Google Drive Blackthink/avg3 searched, no match. No active OneDrive/Microsoft365 connection. No claim about owner-unconnected data. PC offline, not attached/started. No evidence of configured WoL, MyFRITZ, Tailscale, AnyDesk, TeamViewer or Chrome Remote Desktop. No router/configuration changes.
- Lichess local Gen13 deployment is exact match to recovered inference; no existing hosted sponsor deployment verified. Codespaces used technical testing, not verified historical nets; other cloud-provider status not evidence of inaccessible private backups.

## Next
Claude should authenticate the two remote bytes and independently test Gen13 and N7-A on the identical verified MAX recipe and external controls. Prioritize existing local/cloud backups; only actual matching bytes can restore AVG3. Owner can inspect OneDrive Documents/Codex/2026-12-06 and exact filenames without public share. Backup protocol + local manifest verifier are staged in this branch; actual automatic offsite transfer/resume gate must be tested when valid full checkpoints and authorized storage are available.
